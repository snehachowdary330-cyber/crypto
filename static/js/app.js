/* ============================================================
   AudioCrypt – Frontend JavaScript
   ============================================================ */

'use strict';

/* ----------------------------------------------------------------
   AOS Initialisation (landing + dashboard pages)
   ---------------------------------------------------------------- */
document.addEventListener('DOMContentLoaded', () => {
  if (typeof AOS !== 'undefined') {
    AOS.init({ once: true, duration: 700, easing: 'ease-out-cubic' });
  }

  initNavbar();
  initSidebar();
  initLoginPage();
  initHeroWaveform();
  initDropZone();
  initCharCounter();
  initPasswordToggle('toggleAesKey', 'aesKey', 'aesKeyEye');
  initFormSpinner('hideForm', 'hideBtn', 'hideBtnText', 'hideSpinner');
  initFormSpinner('extractForm', 'extractBtn', 'extractBtnText', 'extractSpinner');
  initScrollSpy();
});

/* ================================================================
   NAVBAR – scroll class + smooth anchor links
   ================================================================ */
function initNavbar() {
  const nav = document.getElementById('mainNavbar');
  if (!nav) return;

  window.addEventListener('scroll', () => {
    nav.classList.toggle('scrolled', window.scrollY > 50);
  });

  // Smooth scroll for anchor links
  document.querySelectorAll('a[href^="#"]').forEach(link => {
    link.addEventListener('click', e => {
      const target = document.querySelector(link.getAttribute('href'));
      if (target) {
        e.preventDefault();
        target.scrollIntoView({ behavior: 'smooth', block: 'start' });
        // Close mobile menu if open
        const navCollapse = document.getElementById('navbarNav');
        if (navCollapse && navCollapse.classList.contains('show')) {
          bootstrap.Collapse.getInstance(navCollapse)?.hide();
        }
      }
    });
  });
}

/* ================================================================
   SIDEBAR – toggle for dashboard pages
   ================================================================ */
function initSidebar() {
  const sidebar = document.getElementById('sidebar');
  const toggle  = document.getElementById('sidebarToggle');
  if (!sidebar || !toggle) return;

  // Create overlay
  const overlay = document.createElement('div');
  overlay.className = 'sidebar-overlay';
  document.body.appendChild(overlay);

  const openSidebar = () => {
    sidebar.classList.add('open');
    overlay.classList.add('active');
  };
  const closeSidebar = () => {
    sidebar.classList.remove('open');
    overlay.classList.remove('active');
  };

  toggle.addEventListener('click', () => {
    sidebar.classList.contains('open') ? closeSidebar() : openSidebar();
  });
  overlay.addEventListener('click', closeSidebar);
}

/* ================================================================
   LOGIN PAGE – password show/hide
   ================================================================ */
function initLoginPage() {
  initPasswordToggle('togglePassword', 'password', 'eyeIcon');

  const form = document.getElementById('loginForm');
  if (!form) return;
  form.addEventListener('submit', () => {
    const btn    = document.getElementById('loginBtn');
    const text   = document.getElementById('loginBtnText');
    const spinner = document.getElementById('loginSpinner');
    if (btn && text && spinner) {
      btn.disabled = true;
      text.classList.add('d-none');
      spinner.classList.remove('d-none');
    }
  });
}

/* ================================================================
   PASSWORD TOGGLE (generic)
   ================================================================ */
function initPasswordToggle(btnId, inputId, iconId) {
  const btn   = document.getElementById(btnId);
  const input = document.getElementById(inputId);
  const icon  = document.getElementById(iconId);
  if (!btn || !input || !icon) return;

  btn.addEventListener('click', () => {
    const isPassword = input.type === 'password';
    input.type = isPassword ? 'text' : 'password';
    icon.className = isPassword ? 'fas fa-eye-slash' : 'fas fa-eye';
  });
}

/* ================================================================
   HERO WAVEFORM ANIMATION
   ================================================================ */
function initHeroWaveform() {
  const canvas = document.getElementById('waveCanvas');
  if (!canvas) return;

  const ctx = canvas.getContext('2d');
  const W   = canvas.width;
  const H   = canvas.height;
  let t     = 0;
  let animId;

  function drawWave() {
    ctx.clearRect(0, 0, W, H);

    const waves = [
      { color: 'rgba(0,212,255,0.7)',  amp: 28, freq: 0.035, speed: 0.06, phase: 0     },
      { color: 'rgba(123,47,247,0.5)', amp: 18, freq: 0.055, speed: 0.04, phase: Math.PI / 3 },
      { color: 'rgba(0,212,255,0.3)',  amp: 12, freq: 0.025, speed: 0.08, phase: Math.PI / 2 },
    ];

    waves.forEach(w => {
      ctx.beginPath();
      ctx.strokeStyle = w.color;
      ctx.lineWidth = 2;

      for (let x = 0; x <= W; x++) {
        // Combine two sine waves for more organic shape
        const y = H / 2
          + Math.sin(x * w.freq + t * w.speed + w.phase) * w.amp
          + Math.sin(x * w.freq * 1.7 + t * w.speed * 0.6 + w.phase) * (w.amp * 0.4);

        x === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
      }
      ctx.stroke();
    });

    t += 1;
    animId = requestAnimationFrame(drawWave);
  }

  drawWave();

  // Clean up if user navigates away
  window.addEventListener('pagehide', () => cancelAnimationFrame(animId));
}

/* ================================================================
   DRAG-AND-DROP ZONE
   ================================================================ */
function initDropZone() {
  const zone   = document.getElementById('dropZone');
  const input  = document.querySelector('.drop-zone-input');
  const inner  = document.getElementById('dropZoneInner');
  const info   = document.getElementById('fileInfo');
  if (!zone || !input) return;

  // Click on zone triggers file input
  zone.addEventListener('click', e => {
    if (e.target !== input) input.click();
  });

  input.addEventListener('change', () => showFileInfo(input.files[0]));

  zone.addEventListener('dragover', e => {
    e.preventDefault();
    zone.classList.add('dragover');
  });
  zone.addEventListener('dragleave', () => zone.classList.remove('dragover'));
  zone.addEventListener('drop', e => {
    e.preventDefault();
    zone.classList.remove('dragover');
    const file = e.dataTransfer.files[0];
    if (file) {
      // Validate extension
      if (!file.name.toLowerCase().match(/\.(wav|mp3)$/)) {
        showToast('Only WAV and MP3 files are supported.', 'error');
        return;
      }
      // Assign to input
      const dt = new DataTransfer();
      dt.items.add(file);
      input.files = dt.files;
      showFileInfo(file);
    }
  });

  function showFileInfo(file) {
    if (!file || !info) return;
    const sizeMB = (file.size / 1024 / 1024).toFixed(2);
    info.innerHTML = `<i class="fas fa-file-audio me-2"></i>${file.name} <span class="ms-2">(${sizeMB} MB)</span>`;
    info.classList.remove('d-none');

    if (file.size > 50 * 1024 * 1024) {
      showToast('File exceeds 50 MB limit.', 'error');
      info.innerHTML = `<i class="fas fa-exclamation-circle me-2 text-red"></i>File too large (max 50 MB)`;
    }

    // Update drop zone inner text
    if (inner) {
      inner.querySelector('.drop-zone-text').textContent = file.name;
      inner.querySelector('.drop-zone-sub').textContent  = `${sizeMB} MB`;
    }
  }
}

/* ================================================================
   CHARACTER COUNTER
   ================================================================ */
function initCharCounter() {
  const textarea = document.getElementById('message');
  const counter  = document.getElementById('charCounter');
  if (!textarea || !counter) return;

  const max = parseInt(textarea.getAttribute('maxlength') || '5000', 10);

  textarea.addEventListener('input', () => {
    const len = textarea.value.length;
    counter.textContent = `${len} / ${max}`;
    counter.className = 'char-counter';
    if (len > max * 0.9) counter.classList.add('danger');
    else if (len > max * 0.75) counter.classList.add('warning');
  });
}

/* ================================================================
   FORM SUBMIT SPINNER
   ================================================================ */
function initFormSpinner(formId, btnId, textId, spinnerId) {
  const form    = document.getElementById(formId);
  const btn     = document.getElementById(btnId);
  const text    = document.getElementById(textId);
  const spinner = document.getElementById(spinnerId);
  if (!form || !btn || !text || !spinner) return;

  form.addEventListener('submit', e => {
    // Basic client-side validation
    const fileInput = form.querySelector('input[type="file"]');
    const keyInput  = form.querySelector('#aesKey');
    const msgInput  = form.querySelector('#message');

    let valid = true;

    if (fileInput && !fileInput.files.length) {
      showToast('Please select a WAV file.', 'error');
      valid = false;
    }
    if (keyInput && keyInput.value.trim() === '') {
      showToast('AES key cannot be empty.', 'error');
      valid = false;
    }
    if (msgInput && msgInput.value.trim() === '') {
      showToast('Secret message cannot be empty.', 'error');
      valid = false;
    }

    if (!valid) { e.preventDefault(); return; }

    btn.disabled = true;
    text.classList.add('d-none');
    spinner.classList.remove('d-none');
  });
}

/* ================================================================
   COPY EXTRACTED MESSAGE
   ================================================================ */
function copyExtractedMessage() {
  const box = document.getElementById('extractedMessage');
  if (!box) return;
  navigator.clipboard.writeText(box.textContent.trim())
    .then(() => showToast('Message copied to clipboard!', 'success'))
    .catch(() => showToast('Could not copy. Please copy manually.', 'error'));
}

/* ================================================================
   SCROLL SPY – highlight active nav link
   ================================================================ */
function initScrollSpy() {
  const sections = document.querySelectorAll('section[id]');
  const navLinks = document.querySelectorAll('.navbar-nav .nav-link');
  if (!sections.length || !navLinks.length) return;

  const observer = new IntersectionObserver(entries => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        navLinks.forEach(link => {
          const href = link.getAttribute('href');
          link.classList.toggle('active-nav', href === '#' + entry.target.id);
        });
      }
    });
  }, { threshold: 0.4 });

  sections.forEach(s => observer.observe(s));
}

/* ================================================================
   TOAST NOTIFICATIONS
   ================================================================ */
function showToast(message, type = 'info') {
  const container = document.getElementById('toastContainer');
  if (!container) return;

  const colorMap = { success: 'text-success', error: 'text-danger', info: 'text-info' };
  const iconMap  = { success: 'fa-check-circle', error: 'fa-times-circle', info: 'fa-info-circle' };
  const borderMap = { success: 'toast-success-cyber', error: 'toast-error-cyber', info: '' };

  const id   = 'toast-' + Date.now();
  const html = `
    <div id="${id}" class="toast toast-cyber ${borderMap[type]} align-items-center border-0" role="alert" aria-live="assertive">
      <div class="d-flex align-items-center p-2">
        <i class="fas ${iconMap[type] || 'fa-info-circle'} ${colorMap[type] || ''} me-2 fs-5"></i>
        <div class="toast-body p-0">${message}</div>
        <button type="button" class="btn-close btn-close-white ms-auto me-1" data-bs-dismiss="toast"></button>
      </div>
    </div>`;

  container.insertAdjacentHTML('beforeend', html);
  const toastEl = document.getElementById(id);
  const bsToast = new bootstrap.Toast(toastEl, { delay: 4000 });
  bsToast.show();
  toastEl.addEventListener('hidden.bs.toast', () => toastEl.remove());
}

/* ================================================================
   NAVBAR active-nav style (CSS helper)
   ================================================================ */
const style = document.createElement('style');
style.textContent = `.active-nav { color: var(--cyan) !important; }`;
document.head.appendChild(style);
