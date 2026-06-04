# AudioCrypt – Secure Audio Steganography Platform

> Hide confidential messages inside WAV audio files using **AES-128 encryption** and **LSB steganography**.

---

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Installation](#installation)
- [Running Locally](#running-locally)
- [Using Ngrok (Public URL)](#using-ngrok-public-url)
- [Default Credentials](#default-credentials)
- [Encryption Workflow](#encryption-workflow)
- [Steganography Workflow](#steganography-workflow)
- [Security Notes](#security-notes)

---

## Overview

AudioCrypt is a production-ready web application that allows users to:

1. **Encrypt** a secret message using AES-128 in CBC mode.
2. **Embed** the encrypted payload invisibly inside a WAV audio file using LSB steganography.
3. **Extract** and **decrypt** the hidden message using the same AES key.

All processing happens locally — no data is sent to external servers, and plaintext messages are never written to disk.

---

## Features

| Feature | Description |
|---|---|
| AES-128-CBC Encryption | Military-grade encryption with a random IV per message |
| LSB Steganography | Embeds payload in least-significant bits of audio samples |
| Auto Payload Detection | 32-bit length header stored in audio; no manual input needed |
| Session Authentication | Flask session-based login with protected routes |
| Drag-and-Drop Upload | Intuitive WAV file upload with client-side validation |
| Character Counter | Real-time message length feedback |
| Download Output | One-click download of the stego audio |
| Toast Notifications | Non-intrusive status messages |
| Responsive UI | Mobile-first Bootstrap 5 dashboard |

---

## Tech Stack

### Backend
- Python 3.11
- Flask
- NumPy
- SciPy (`scipy.io.wavfile`)
- PyCryptodome (AES encryption)
- Pyngrok (optional tunnelling)
- Gunicorn (production server)

### Frontend
- HTML5 / CSS3
- Bootstrap 5.3
- Bootstrap Icons
- Font Awesome 6
- AOS (Animate On Scroll)
- Vanilla JavaScript

---

## Project Structure

```
audiocrypt/
├── app.py                  # Flask application (routes, encryption, steganography)
├── requirements.txt        # Python dependencies
├── README.md
│
├── uploads/                # Temporary upload directory (auto-cleaned)
├── outputs/                # Generated stego audio files
│
├── templates/
│   ├── landing.html        # Public landing page
│   ├── login.html          # Login page
│   ├── home.html           # Dashboard
│   ├── hide.html           # Hide message module
│   └── extract.html        # Extract message module
│
└── static/
    ├── css/
    │   └── style.css       # Global stylesheet (dark cyberpunk theme)
    ├── js/
    │   └── app.js          # Frontend logic (waveform, drag-drop, toasts)
    └── images/             # Static images (optional)
```

---

## Installation

### Prerequisites
- Python 3.9 or higher
- pip

### Steps

```bash
# 1. Clone or download the project
cd audiocrypt

# 2. (Recommended) Create and activate a virtual environment
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt
```

---

## Running Locally

```bash
python app.py
```

The application starts on `http://localhost:5000`.

| URL | Description |
|---|---|
| `http://localhost:5000/` | Landing page (public) |
| `http://localhost:5000/login` | Login page |
| `http://localhost:5000/home` | Dashboard (auth required) |
| `http://localhost:5000/hide` | Hide a message (auth required) |
| `http://localhost:5000/extract` | Extract a message (auth required) |

---

## Using Ngrok (Public URL)

To expose AudioCrypt to the internet during development:

```python
# Add to app.py (bottom) before app.run():
from pyngrok import ngrok
public_url = ngrok.connect(5000)
print("Public URL:", public_url)
```

Or from the terminal:

```bash
ngrok http 5000
```

> **Note:** Ngrok requires an account token for stable sessions: `ngrok config add-authtoken <your_token>`

---

## Default Credentials

| Field | Value |
|---|---|
| Username | `admin` |
| Password | `admin123` |

> Change these in `app.py` before deploying to production.

---

## Encryption Workflow

```
plaintext message
       │
       ▼
AES-128-CBC encrypt
  key   = user key (padded/truncated to 16 bytes)
  iv    = os.urandom(16)   ← fresh per message
       │
       ▼
payload = iv (16 bytes) + ciphertext
       │
       ▼
length_prefix = struct.pack(">I", len(payload))   ← 4 bytes
       │
       ▼
full_data = length_prefix + payload
       │
       ▼
embed into WAV via LSB steganography
```

### Key Preparation

```python
key_bytes = key.encode('utf-8')
if len(key_bytes) < 16:
    key_bytes = key_bytes.ljust(16, b'\0')   # right-pad with null bytes
else:
    key_bytes = key_bytes[:16]               # truncate to 16 bytes
```

---

## Steganography Workflow

### Embedding (Hide)

```
For each bit in full_data:
  sample[i] = (sample[i] & ~1) | bit
  i += 1
```

Only the **least significant bit** of each 16-bit PCM sample is modified. The audible difference is imperceptible.

### Extraction

```
1. Read bits 0–31 → decode as big-endian uint32 → payload_length
2. Read next (payload_length × 8) bits → reconstruct bytes
3. payload[0:16]  = IV
4. payload[16:]   = AES ciphertext
5. AES-CBC decrypt with user key + recovered IV
6. PKCS7 unpad → original plaintext
```

---

## Security Notes

| Concern | Mitigation |
|---|---|
| Plaintext storage | Messages are never written to disk in plaintext |
| Upload cleanup | Input files are deleted immediately after processing |
| Session security | Flask session with `os.urandom(32)` secret key |
| Path traversal | `werkzeug.utils.secure_filename` used for all uploads |
| IV reuse | Fresh `os.urandom(16)` IV for every encrypt operation |
| File validation | Extension check + WAV read validation |
| Input sanitisation | Form inputs stripped and length-checked |

> For production deployment, also consider: HTTPS (TLS), rate limiting, and replacing the hardcoded credentials with a proper user database.

---

## License

MIT — free to use, modify, and distribute.

---

*© 2026 AudioCrypt. All Rights Reserved.*
