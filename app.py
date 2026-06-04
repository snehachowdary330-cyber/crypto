import os
import io
import struct
import numpy as np
from flask import (
    Flask, render_template, request, redirect,
    url_for, session, send_file, flash, jsonify
)
from scipy.io import wavfile
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad, unpad
from werkzeug.utils import secure_filename

try:
    import imageio_ffmpeg
    FFMPEG_EXE = imageio_ffmpeg.get_ffmpeg_exe()
except ImportError:
    FFMPEG_EXE = None

# ---------------------------------------------------------------------------
# App Configuration
# ---------------------------------------------------------------------------
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", os.urandom(32))

BASE_DIR     = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
OUTPUT_FOLDER = os.path.join(BASE_DIR, "outputs")
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB
ALLOWED_EXTENSIONS = {"wav", "mp3"}

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["OUTPUT_FOLDER"] = OUTPUT_FOLDER
app.config["MAX_CONTENT_LENGTH"] = MAX_FILE_SIZE

# Ensure directories exist at startup
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

# ---------------------------------------------------------------------------
# Credentials  (change before deploying to production)
# ---------------------------------------------------------------------------
VALID_USERNAME = "admin"
VALID_PASSWORD = "admin123"

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def allowed_file(filename: str) -> bool:
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


def convert_to_wav(src_path: str) -> str:
    """
    If *src_path* is an MP3, decode it to a 16-bit PCM WAV using the
    bundled ffmpeg binary (imageio-ffmpeg).  WAV files are returned as-is.
    """
    ext = src_path.rsplit(".", 1)[-1].lower()
    if ext == "wav":
        return src_path

    if not FFMPEG_EXE:
        raise RuntimeError(
            "imageio-ffmpeg is not installed. Run: pip install imageio-ffmpeg"
        )

    import subprocess
    wav_path = src_path.rsplit(".", 1)[0] + "_converted.wav"

    # -y          overwrite output without asking
    # -i          input file
    # -acodec     output codec: 16-bit signed PCM
    # -ar 44100   resample to 44.1 kHz (standard)
    # -ac 1       downmix to mono
    cmd = [
        FFMPEG_EXE,
        "-y",
        "-i", src_path,
        "-acodec", "pcm_s16le",
        "-ar", "44100",
        "-ac", "1",
        wav_path,
    ]
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode != 0:
        err = result.stderr.decode("utf-8", errors="replace")[-300:]
        raise RuntimeError(f"ffmpeg conversion failed: {err}")

    return wav_path


def prepare_aes_key(raw_key: str) -> bytes:
    """Pad or truncate the user-supplied key to exactly 16 bytes (AES-128)."""
    key_bytes = raw_key.encode("utf-8")
    if len(key_bytes) < 16:
        key_bytes = key_bytes.ljust(16, b"\0")
    else:
        key_bytes = key_bytes[:16]
    return key_bytes


def aes_encrypt(message: str, key: str) -> bytes:
    """Encrypt *message* with AES-128-CBC.  Returns IV + ciphertext."""
    key_bytes = prepare_aes_key(key)
    iv = os.urandom(16)
    cipher = AES.new(key_bytes, AES.MODE_CBC, iv)
    ciphertext = cipher.encrypt(pad(message.encode("utf-8"), AES.block_size))
    return iv + ciphertext


def aes_decrypt(data: bytes, key: str) -> str:
    """Decrypt AES-128-CBC blob (IV prepended). Returns plaintext string."""
    key_bytes = prepare_aes_key(key)
    iv = data[:16]
    ciphertext = data[16:]
    cipher = AES.new(key_bytes, AES.MODE_CBC, iv)
    plaintext = unpad(cipher.decrypt(ciphertext), AES.block_size)
    return plaintext.decode("utf-8")


def embed_payload(audio_samples: np.ndarray, payload: bytes) -> np.ndarray:
    """
    LSB steganography: embed payload into the least significant bits of
    *audio_samples* (1-D int16 array).

    Payload structure on disk:
        [4 bytes big-endian uint32 = payload length] [payload bytes]
    """
    samples = audio_samples.astype(np.int16).copy()
    length_prefix = struct.pack(">I", len(payload))
    full_data = length_prefix + payload

    required_bits = len(full_data) * 8
    if required_bits > len(samples):
        raise ValueError(
            f"Audio file too short for the message. "
            f"Need {required_bits} samples, have {len(samples)}."
        )

    bit_index = 0
    for byte in full_data:
        for bit_pos in range(7, -1, -1):
            bit = (byte >> bit_pos) & 1
            samples[bit_index] = (samples[bit_index] & ~1) | bit
            bit_index += 1

    return samples


def extract_payload(audio_samples: np.ndarray) -> bytes:
    """
    Reverse of embed_payload. Reads the 32-bit length header first, then
    extracts exactly that many bytes.
    """
    samples = audio_samples.astype(np.int16)

    def read_bits(num_bits: int, start: int) -> tuple[int, int]:
        value = 0
        for i in range(num_bits):
            value = (value << 1) | (int(samples[start + i]) & 1)
        return value, start + num_bits

    # Read 32-bit length prefix
    if len(samples) < 32:
        raise ValueError("Audio file is too short to contain a valid payload.")

    payload_len, idx = read_bits(32, 0)

    if payload_len == 0 or payload_len > len(samples) // 8:
        raise ValueError("No hidden message found in this audio file.")

    required_samples = 32 + payload_len * 8
    if len(samples) < required_samples:
        raise ValueError("Audio does not contain valid payload (file may be corrupted).")

    payload = bytearray()
    for _ in range(payload_len):
        byte_val, idx = read_bits(8, idx)
        payload.append(byte_val)

    return bytes(payload)


def login_required(f):
    """Decorator that redirects to /login if the user is not authenticated."""
    from functools import wraps

    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("logged_in"):
            flash("Please log in to access this page.", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)

    return decorated


# ---------------------------------------------------------------------------
# Routes – Public
# ---------------------------------------------------------------------------

@app.route("/")
def landing():
    return render_template("landing.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("logged_in"):
        return redirect(url_for("home"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if username == VALID_USERNAME and password == VALID_PASSWORD:
            session["logged_in"] = True
            session["username"] = username
            flash("Welcome back, " + username + "!", "success")
            return redirect(url_for("home"))
        else:
            flash("Invalid username or password.", "danger")

    return render_template("login.html")


# ---------------------------------------------------------------------------
# Routes – Protected
# ---------------------------------------------------------------------------

@app.route("/logout")
@login_required
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


@app.route("/home")
@login_required
def home():
    return render_template("home.html", username=session.get("username"))


@app.route("/hide", methods=["GET", "POST"])
@login_required
def hide():
    if request.method == "GET":
        return render_template("hide.html")

    # --- POST: process the form ---
    wav_file = request.files.get("wav_file")
    message  = request.form.get("message", "").strip()
    key      = request.form.get("aes_key", "").strip()

    # Input validation
    if not wav_file or wav_file.filename == "":
        flash("Please upload a WAV file.", "danger")
        return render_template("hide.html")

    if not allowed_file(wav_file.filename):
        flash("Only WAV files are supported.", "danger")
        return render_template("hide.html")

    if not message:
        flash("Secret message cannot be empty.", "danger")
        return render_template("hide.html")

    if not key:
        flash("AES key cannot be empty.", "danger")
        return render_template("hide.html")

    # Save upload
    filename = secure_filename(wav_file.filename)
    upload_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
    wav_file.save(upload_path)
    converted_path = None   # track any extra temp file for cleanup

    try:
        # Convert MP3 → WAV if needed
        try:
            wav_path = convert_to_wav(upload_path)
        except RuntimeError as re:
            flash(str(re), "danger")
            return render_template("hide.html")
        except Exception:
            flash("Could not decode MP3. Make sure ffmpeg is installed. Download from https://ffmpeg.org/download.html and add to PATH.", "danger")
            return render_template("hide.html")

        if wav_path != upload_path:
            converted_path = wav_path

        # Read audio
        rate, audio_data = wavfile.read(wav_path)

        # Flatten stereo to mono (first channel)
        if audio_data.ndim > 1:
            audio_data = audio_data[:, 0]

        # Ensure int16
        audio_data = audio_data.astype(np.int16)

        original_size = os.path.getsize(upload_path)

        # Encrypt
        encrypted_payload = aes_encrypt(message, key)
        payload_size = len(encrypted_payload)

        # Embed
        stego_samples = embed_payload(audio_data, encrypted_payload)

        # Write output WAV
        output_filename = "encrypted_audio.wav"
        output_path = os.path.join(app.config["OUTPUT_FOLDER"], output_filename)
        wavfile.write(output_path, rate, stego_samples)
        output_size = os.path.getsize(output_path)

        stats = {
            "audio_size":   f"{original_size / 1024:.1f} KB",
            "payload_size": f"{payload_size} bytes",
            "output_size":  f"{output_size / 1024:.1f} KB",
            "sample_rate":  f"{rate} Hz",
            "samples":      f"{len(stego_samples):,}",
        }

        flash("Message successfully hidden in the audio file!", "success")
        return render_template("hide.html", stats=stats, download_ready=True)

    except ValueError as ve:
        flash(str(ve), "danger")
        return render_template("hide.html")
    except Exception as e:
        flash(f"An error occurred: {str(e)}", "danger")
        return render_template("hide.html")
    finally:
        # Clean up upload
        if os.path.exists(upload_path):
            os.remove(upload_path)
        if converted_path and os.path.exists(converted_path):
            os.remove(converted_path)


@app.route("/download_output")
@login_required
def download_output():
    output_path = os.path.join(app.config["OUTPUT_FOLDER"], "encrypted_audio.wav")
    if not os.path.exists(output_path):
        flash("No output file available for download.", "warning")
        return redirect(url_for("hide"))
    return send_file(output_path, as_attachment=True, attachment_filename="encrypted_audio.wav")


@app.route("/extract", methods=["GET", "POST"])
@login_required
def extract():
    if request.method == "GET":
        return render_template("extract.html")

    wav_file = request.files.get("wav_file")
    key      = request.form.get("aes_key", "").strip()

    if not wav_file or wav_file.filename == "":
        flash("Please upload a WAV file.", "danger")
        return render_template("extract.html")

    if not allowed_file(wav_file.filename):
        flash("Only WAV files are supported.", "danger")
        return render_template("extract.html")

    if not key:
        flash("AES key cannot be empty.", "danger")
        return render_template("extract.html")

    filename = secure_filename(wav_file.filename)
    upload_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
    wav_file.save(upload_path)
    converted_path = None

    try:
        # Convert MP3 → WAV if needed
        try:
            wav_path = convert_to_wav(upload_path)
        except RuntimeError as re:
            flash(str(re), "danger")
            return render_template("extract.html")
        except Exception:
            flash("Could not decode MP3. Make sure ffmpeg is installed. Download from https://ffmpeg.org/download.html and add to PATH.", "danger")
            return render_template("extract.html")

        if wav_path != upload_path:
            converted_path = wav_path

        rate, audio_data = wavfile.read(wav_path)

        if audio_data.ndim > 1:
            audio_data = audio_data[:, 0]

        audio_data = audio_data.astype(np.int16)

        # Extract encrypted payload
        encrypted_payload = extract_payload(audio_data)

        # Decrypt
        try:
            secret_message = aes_decrypt(encrypted_payload, key)
        except (ValueError, KeyError, UnicodeDecodeError):
            flash("Invalid decryption key or corrupted payload.", "danger")
            return render_template("extract.html")

        flash("Message extracted successfully!", "success")
        return render_template("extract.html", secret_message=secret_message)

    except ValueError as ve:
        flash(str(ve), "danger")
        return render_template("extract.html")
    except Exception as e:
        flash(f"An error occurred: {str(e)}", "danger")
        return render_template("extract.html")
    finally:
        if os.path.exists(upload_path):
            os.remove(upload_path)
        if converted_path and os.path.exists(converted_path):
            os.remove(converted_path)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
