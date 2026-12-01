/* ════════════════════════════════════════════════════════════════════════════
   VDO Downloader — Frontend Application Logic
   Compliant with DESIGN.md specifications
   ════════════════════════════════════════════════════════════════════════════ */

'use strict';

// ── DOM Elements ─────────────────────────────────────────────────────────────
const urlInput        = document.getElementById('url-input');
const pasteBtn        = document.getElementById('paste-btn');
const analyzeBtn      = document.getElementById('analyze-btn');
const analyzeSpinner  = document.getElementById('analyze-spinner');
const analyzeIcon     = document.getElementById('analyze-icon');
const analyzeText     = document.getElementById('analyze-text');
const platformHint    = document.getElementById('platform-hint');

const infoCard        = document.getElementById('info-card');
const thumb           = document.getElementById('thumb');
const durationBadge   = document.getElementById('duration-badge');
const infoPlatform    = document.getElementById('info-platform');
const infoTitle       = document.getElementById('info-title');
const infoUploader    = document.getElementById('info-uploader');
const infoViews       = document.getElementById('info-views');
const qualitySel      = document.getElementById('quality-sel');
const formatSel       = document.getElementById('format-sel');
const downloadBtn     = document.getElementById('download-btn');

const progressCard    = document.getElementById('progress-card');
const progSpinner     = document.getElementById('prog-spinner');
const progStatus      = document.getElementById('prog-status');
const progPct         = document.getElementById('prog-pct');
const progBarFill     = document.getElementById('prog-bar-fill');
const progBarWrap     = document.getElementById('prog-bar-wrap');
const progStats       = document.getElementById('prog-stats');

const successCard     = document.getElementById('success-card');
const successFilename = document.getElementById('success-filename');
const successFilesize = document.getElementById('success-filesize');
const dlLink          = document.getElementById('dl-link');
const newDownloadBtn  = document.getElementById('new-download-btn');

const errorCard       = document.getElementById('error-card');
const errorMsg        = document.getElementById('error-msg');
const retryBtn        = document.getElementById('retry-btn');

const profileCard     = document.getElementById('profile-card');
const profilePlatform = document.getElementById('profile-platform');
const profileTitle    = document.getElementById('profile-title');
const bulkLimitSel    = document.getElementById('bulk-limit-sel');
const bulkMediaSel    = document.getElementById('bulk-media-sel');
const bulkDownloadBtn = document.getElementById('bulk-download-btn');
const cookieDot       = document.getElementById('cookie-dot');
const cookieStatusTxt = document.getElementById('cookie-status-text');
const cookieFileInput = document.getElementById('cookie-file-input');
const cookieUploadBtn   = document.getElementById('cookie-upload-btn');
const cookieDeleteBtn   = document.getElementById('cookie-delete-btn');
const errorCookieBtn    = document.getElementById('error-cookie-btn');
const globalCookieBtn   = document.getElementById('global-cookie-btn');
const globalCookieDot   = document.getElementById('global-cookie-dot');
const globalCookieLabel = document.getElementById('global-cookie-label');

// ── State ────────────────────────────────────────────────────────────────────
let currentUrl = '';
let currentInfo = null;
let activeWs = null;
let pollTimer = null;
let currentJobId = null;

// ── Platform Detection ───────────────────────────────────────────────────────
const PLATFORMS = [
  { name: 'YouTube', pattern: /youtube\.com|youtu\.be/i },
  { name: 'Facebook', pattern: /facebook\.com|fb\.watch|fb\.com/i },
  { name: 'Instagram', pattern: /instagram\.com/i },
  { name: 'TikTok', pattern: /tiktok\.com|vm\.tiktok\.com/i },
  { name: 'X / Twitter', pattern: /twitter\.com|x\.com/i },
];

function detectPlatform(url) {
  for (const p of PLATFORMS) {
    if (p.pattern.test(url)) return p;
  }
  return null;
}

// ── Helpers ──────────────────────────────────────────────────────────────────
function formatBytes(bytes) {
  if (!bytes) return '';
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  if (bytes < 1024 ** 3) return `${(bytes / 1024 ** 2).toFixed(1)} MB`;
  return `${(bytes / 1024 ** 3).toFixed(2)} GB`;
}

function formatDuration(secs) {
  if (!secs) return '';
  const h = Math.floor(secs / 3600);
  const m = Math.floor((secs % 3600) / 60);
  const s = secs % 60;
  return h > 0
    ? `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
    : `${m}:${String(s).padStart(2, '0')}`;
}

function formatViews(n) {
  if (!n) return '';
  if (n >= 1e9) return `${(n / 1e9).toFixed(1)}B ครั้ง`;
  if (n >= 1e6) return `${(n / 1e6).toFixed(1)}M ครั้ง`;
  if (n >= 1e3) return `${(n / 1e3).toFixed(1)}K ครั้ง`;
  return `${n} ครั้ง`;
}

function formatSpeed(bps) {
  if (!bps) return '';
  return `${formatBytes(bps)}/s`;
}

function hideAll() {
  [infoCard, profileCard, progressCard, successCard, errorCard].forEach(el => {
    if (el) el.classList.add('hidden');
  });
}

function showCard(el) {
  hideAll();
  el.classList.remove('hidden');
}

function setAnalyzeBusy(busy) {
  analyzeBtn.disabled = busy;
  if (analyzeSpinner && analyzeIcon && analyzeText) {
    if (busy) {
      analyzeSpinner.classList.remove('hidden');
      analyzeIcon.classList.add('hidden');
      analyzeText.textContent = 'กำลังวิเคราะห์...';
    } else {
      analyzeSpinner.classList.add('hidden');
      analyzeIcon.classList.remove('hidden');
      analyzeText.textContent = 'วิเคราะห์ลิงก์';
    }
  }
}

// ── Live URL Input Hint ──────────────────────────────────────────────────────
urlInput.addEventListener('input', () => {
  const val = urlInput.value.trim();
  if (!val) {
    platformHint.innerHTML = '';
    return;
  }
  const p = detectPlatform(val);
  if (p) {
    platformHint.innerHTML = `<span class="platform-detected">ตรวจพบ: ${p.name}</span>`;
  } else {
    platformHint.innerHTML = '';
  }
});

// ── Paste from Clipboard ─────────────────────────────────────────────────────
pasteBtn.addEventListener('click', async () => {
  try {
    const text = await navigator.clipboard.readText();
    if (text) {
      urlInput.value = text.trim();
      urlInput.dispatchEvent(new Event('input'));
      urlInput.focus();
    }
  } catch {
    urlInput.focus();
  }
});

// ── Analyze Action ───────────────────────────────────────────────────────────
analyzeBtn.addEventListener('click', analyze);
urlInput.addEventListener('keydown', e => {
  if (e.key === 'Enter') analyze();
});

async function analyze() {
  const url = urlInput.value.trim();
  if (!url) {
    urlInput.focus();
    return;
  }

  currentUrl = url;
  setAnalyzeBusy(true);
  hideAll();
  platformHint.textContent = 'กำลังเชื่อมต่อและดึงข้อมูลสตรีม...';

  try {
    const res = await fetch('/api/info', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url }),
    });

    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'ไม่สามารถประมวลผลข้อมูลวิดีโอได้' }));
      const e = new Error(err.detail || 'เกิดข้อผิดพลาดในการวิเคราะห์ลิงก์');
      e.needsCookies = Boolean(err.needs_cookies);
      throw e;
    }

    const info = await res.json();
    currentInfo = info;
    if (info.is_profile) {
      renderProfileInfo(info);
      await refreshCookieStatus();
      showCard(profileCard);
    } else {
      renderInfo(info);
      showCard(infoCard);
    }
    platformHint.textContent = '';

  } catch (e) {
    showErrorCard(
      e.message || 'ไม่สามารถวิเคราะห์ URL นี้ได้ โปรดตรวจสอบความถูกต้องของลิงก์',
      Boolean(e.needsCookies)
    );
    platformHint.textContent = '';
  } finally {
    setAnalyzeBusy(false);
  }
}

// ── Render Info Card ─────────────────────────────────────────────────────────
function renderInfo(info) {
  thumb.src = info.thumbnail || '';
  thumb.alt = info.title || 'ภาพตัวอย่างวิดีโอ';
  durationBadge.textContent = formatDuration(info.duration) || 'LIVE';
  infoPlatform.textContent = info.platform || 'STREAM';
  infoTitle.textContent = info.title || 'วิดีโอไม่มีชื่อ';
  infoUploader.textContent = info.uploader ? `ผู้เผยแพร่: ${info.uploader}` : '';
  infoViews.textContent = info.view_count ? `ยอดรับชม: ${formatViews(info.view_count)}` : '';

  // Options configuration
  qualitySel.innerHTML = '<option value="best">สูงสุด (Best Available)</option>';
  const heightLabels = {
    2160: '4K 2160p Ultra HD',
    1440: '2K 1440p Quad HD',
    1080: '1080p Full HD',
    720: '720p HD',
    480: '480p SD',
    360: '360p',
    240: '240p',
    144: '144p'
  };

  if (info.available_heights && info.available_heights.length > 0) {
    for (const h of info.available_heights) {
      const label = heightLabels[h] || `${h}p`;
      qualitySel.innerHTML += `<option value="${h}">${label}</option>`;
    }
  } else {
    ['1080', '720', '480', '360'].forEach(h => {
      qualitySel.innerHTML += `<option value="${h}">${heightLabels[Number(h)] || h + 'p'}</option>`;
    });
  }
  qualitySel.innerHTML += '<option value="audio">เฉพาะสัญญาณเสียง (Audio Only)</option>';
}

// ── Render Profile Card & Cookie Controls ────────────────────────────────────
function renderProfileInfo(info) {
  if (profilePlatform) profilePlatform.textContent = (info.platform || 'PROFILE').toUpperCase();
  if (profileTitle) profileTitle.textContent = info.title || `โปรไฟล์: ${info.username || ''}`;
  if (bulkDownloadBtn) bulkDownloadBtn.disabled = false;
}

async function refreshCookieStatus() {
  try {
    const res = await fetch('/api/cookies/status');
    const data = await res.json();
    const active = Boolean(data.has_cookies);

    if (cookieDot && cookieStatusTxt) {
      if (active) {
        cookieDot.className = 'cookie-dot active';
        cookieStatusTxt.textContent = 'พร้อมใช้งาน: พบไฟล์ cookies.txt แล้ว';
        if (cookieDeleteBtn) cookieDeleteBtn.classList.remove('hidden');
      } else {
        cookieDot.className = 'cookie-dot missing';
        cookieStatusTxt.textContent = 'ยังไม่มี cookies.txt (อาจโหลดโปรไฟล์ที่จำกัดสิทธิ์ไม่ได้)';
        if (cookieDeleteBtn) cookieDeleteBtn.classList.add('hidden');
      }
    }

    if (globalCookieDot && globalCookieLabel) {
      globalCookieDot.className = active ? 'cookie-dot active' : 'cookie-dot missing';
      globalCookieLabel.textContent = active ? 'cookies.txt: พร้อม' : 'cookies.txt';
    }
  } catch {
    if (cookieDot && cookieStatusTxt) {
      cookieDot.className = 'cookie-dot';
      cookieStatusTxt.textContent = 'ไม่สามารถตรวจสอบสถานะ cookies.txt';
    }
  }
}

if (globalCookieBtn && cookieFileInput) {
  globalCookieBtn.addEventListener('click', () => cookieFileInput.click());
}

if (errorCookieBtn && cookieFileInput) {
  errorCookieBtn.addEventListener('click', () => cookieFileInput.click());
}

if (cookieFileInput) {
  if (cookieUploadBtn) {
    cookieUploadBtn.addEventListener('click', () => cookieFileInput.click());
  }
  cookieFileInput.addEventListener('change', async () => {
    const file = cookieFileInput.files[0];
    if (!file) return;
    const formData = new FormData();
    formData.append('file', file);
    if (cookieUploadBtn) cookieUploadBtn.disabled = true;
    if (errorCookieBtn) errorCookieBtn.disabled = true;
    try {
      const res = await fetch('/api/cookies/upload', { method: 'POST', body: formData });
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: 'อัปโหลดไม่สำเร็จ' }));
        throw new Error(err.detail);
      }
      await refreshCookieStatus();
      // If user uploaded cookies right from an error card, auto-retry immediately
      if (errorCard && !errorCard.classList.contains('hidden') && currentUrl) {
        retryBtn.click();
      }
    } catch (e) {
      alert(e.message || 'ไม่สามารถอัปโหลดไฟล์ cookies.txt ได้');
    } finally {
      if (cookieUploadBtn) cookieUploadBtn.disabled = false;
      if (errorCookieBtn) errorCookieBtn.disabled = false;
      cookieFileInput.value = '';
    }
  });
}

if (cookieDeleteBtn) {
  cookieDeleteBtn.addEventListener('click', async () => {
    cookieDeleteBtn.disabled = true;
    try {
      await fetch('/api/cookies', { method: 'DELETE' });
      await refreshCookieStatus();
    } finally {
      cookieDeleteBtn.disabled = false;
    }
  });
}

if (bulkDownloadBtn) {
  bulkDownloadBtn.addEventListener('click', startBulkDownload);
}

async function startBulkDownload() {
  const url = currentUrl;
  const limit = Number(bulkLimitSel ? bulkLimitSel.value : 10);
  const media_type = bulkMediaSel ? bulkMediaSel.value : 'all';

  bulkDownloadBtn.disabled = true;
  showCard(progressCard);
  setProgress(0, 'กำลังเชื่อมต่อโปรไฟล์และเตรียมดาวน์โหลด...', `เป้าหมายสูงสุด ${limit} รายการ`);

  try {
    const res = await fetch('/api/bulk/start', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url, limit, media_type }),
    });
    if (!res.ok) throw new Error('ไม่สามารถเริ่มงานดาวน์โหลดแบบ Bulk ได้');
    const { job_id } = await res.json();
    currentJobId = job_id;
    openWebSocket(job_id);
  } catch (e) {
    showErrorCard(e.message);
    bulkDownloadBtn.disabled = false;
  }
}

// ── Quality / Format Synchronization ─────────────────────────────────────────
qualitySel.addEventListener('change', () => {
  if (qualitySel.value === 'audio') {
    formatSel.value = 'mp3';
  } else if (['mp3', 'm4a'].includes(formatSel.value)) {
    formatSel.value = 'mp4';
  }
});

formatSel.addEventListener('change', () => {
  if (['mp3', 'm4a'].includes(formatSel.value)) {
    qualitySel.value = 'audio';
  }
});

// ── Download Process ─────────────────────────────────────────────────────────
downloadBtn.addEventListener('click', startDownload);

async function startDownload() {
  const url = currentUrl;
  const quality = qualitySel.value === 'audio' ? 'best' : qualitySel.value;
  const fmt = qualitySel.value === 'audio'
    ? (['mp3', 'm4a'].includes(formatSel.value) ? formatSel.value : 'mp3')
    : formatSel.value;

  downloadBtn.disabled = true;
  showCard(progressCard);
  setProgress(0, 'กำลังเตรียมการเชื่อมต่อดาวน์โหลด...');

  try {
    const res = await fetch('/api/download/start', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url, quality, format: fmt }),
    });

    if (!res.ok) throw new Error('ไม่สามารถเริ่มต้นงานดาวน์โหลดบนเซิร์ฟเวอร์ได้');
    const { job_id } = await res.json();
    currentJobId = job_id;

    openWebSocket(job_id);

  } catch (e) {
    showErrorCard(e.message);
    downloadBtn.disabled = false;
  }
}

// ── WebSocket Telemetry ───────────────────────────────────────────────────────
function openWebSocket(jobId) {
  const proto = location.protocol === 'https:' ? 'wss' : 'ws';
  const ws = new WebSocket(`${proto}://${location.host}/ws/${jobId}`);
  activeWs = ws;

  ws.onmessage = (e) => {
    try {
      handleMessage(JSON.parse(e.data), jobId);
    } catch {}
  };

  ws.onerror = () => {
    ws.close();
    startPolling(jobId);
  };

  ws.onclose = () => {
    if (progressCard && !progressCard.classList.contains('hidden')) {
      startPolling(jobId);
    }
  };
}

function startPolling(jobId) {
  if (pollTimer) clearInterval(pollTimer);
  pollTimer = setInterval(async () => {
    try {
      const res = await fetch(`/api/download/status/${jobId}`);
      const data = await res.json();
      handleMessage(data, jobId);
      if (['complete', 'error'].includes(data.type)) {
        clearInterval(pollTimer);
        pollTimer = null;
      }
    } catch {}
  }, 1000);
}

// ── Telemetry Message Router ─────────────────────────────────────────────────
function handleMessage(msg, jobId) {
  switch (msg.type) {
    case 'status':
      setProgress(null, msg.message || '');
      break;

    case 'bulk_status':
      setProgress(
        msg.total ? Math.round(((msg.current || 0) / msg.total) * 100) : null,
        msg.message || 'กำลังประมวลผลโปรไฟล์...',
        msg.total ? `ความคืบหน้า: ${msg.current || 0} / ${msg.total} รายการ` : ''
      );
      break;

    case 'bulk_progress': {
      const pct = msg.percent || 0;
      setProgress(
        pct,
        msg.message || `กำลังดาวน์โหลดรายการที่ ${msg.current}/${msg.total}...`,
        `โหลดแล้ว ${msg.current} / ${msg.total} รายการ`
      );
      break;
    }

    case 'progress': {
      const pct = msg.percent || 0;
      const stats = [
        formatBytes(msg.downloaded),
        msg.total ? `/ ${formatBytes(msg.total)}` : '',
        msg.speed ? `· ${formatSpeed(msg.speed)}` : '',
        msg.eta ? `· เหลือเวลาประมาณ ${msg.eta} วินาที` : '',
      ].filter(Boolean).join(' ');
      setProgress(pct, `กำลังดาวน์โหลด... ${pct.toFixed(1)}%`, stats);
      break;
    }

    case 'finished':
      setProgress(100, 'ประมวลผลและแปลงรหัสไฟล์...');
      break;

    case 'complete':
      showSuccess(jobId, msg.filename, msg.filesize, msg.is_bulk, msg.file_count);
      downloadBtn.disabled = false;
      if (bulkDownloadBtn) bulkDownloadBtn.disabled = false;
      if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
      break;

    case 'error':
      showErrorCard(msg.message || 'เกิดข้อผิดพลาดในการดาวน์โหลดสตรีม', Boolean(msg.needs_cookies));
      downloadBtn.disabled = false;
      if (bulkDownloadBtn) bulkDownloadBtn.disabled = false;
      if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
      break;
  }
}

// ── Progress UI ──────────────────────────────────────────────────────────────
function setProgress(pct, statusText, statsText) {
  if (statusText !== null) progStatus.textContent = statusText;
  if (pct !== null) {
    progPct.textContent = `${Math.round(pct)}%`;
    progBarFill.style.width = `${pct}%`;
    progBarWrap.setAttribute('aria-valuenow', pct);
  }
  if (statsText !== undefined) progStats.textContent = statsText;
}

// ── Success UI ───────────────────────────────────────────────────────────────
function showSuccess(jobId, filename, filesize, isBulk, fileCount) {
  showCard(successCard);
  successFilename.textContent = filename || 'ไฟล์พร้อมสำหรับการบันทึก';
  const sizePart = filesize ? `ขนาดไฟล์: ${formatBytes(filesize)}` : '';
  const bulkPart = isBulk && fileCount ? ` · รวมทั้งหมด ${fileCount} ไฟล์ (.ZIP)` : '';
  successFilesize.textContent = `${sizePart}${bulkPart}`.trim();
  dlLink.href = `/download/${jobId}`;
  dlLink.setAttribute('download', filename || 'video');
}

// ── Error UI ─────────────────────────────────────────────────────────────────
function showErrorCard(msg, needsCookies = false) {
  showCard(errorCard);
  errorMsg.textContent = msg;
  if (errorCookieBtn) {
    if (needsCookies) {
      errorCookieBtn.classList.remove('hidden');
    } else {
      errorCookieBtn.classList.add('hidden');
    }
  }
}

// ── Reset & Retry Handlers ───────────────────────────────────────────────────
retryBtn.addEventListener('click', () => {
  hideAll();
  if (currentInfo && currentInfo.is_profile) {
    showCard(profileCard);
    if (bulkDownloadBtn) bulkDownloadBtn.disabled = false;
  } else if (currentInfo) {
    showCard(infoCard);
    downloadBtn.disabled = false;
  } else {
    analyzeBtn.click();
  }
});

newDownloadBtn.addEventListener('click', () => {
  urlInput.value = '';
  currentUrl = '';
  currentInfo = null;
  currentJobId = null;
  platformHint.textContent = '';
  downloadBtn.disabled = false;
  if (bulkDownloadBtn) bulkDownloadBtn.disabled = false;
  if (activeWs) { activeWs.close(); activeWs = null; }
  if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
  hideAll();
  urlInput.focus();
});

// ── Auto-fill Clipboard & Cookie Status on Initial Page Load ─────────────────
window.addEventListener('DOMContentLoaded', async () => {
  refreshCookieStatus();
  try {
    const perm = await navigator.permissions.query({ name: 'clipboard-read' });
    if (perm.state === 'granted') {
      const text = await navigator.clipboard.readText();
      if (text && /^https?:\/\//i.test(text)) {
        urlInput.value = text.trim();
        urlInput.dispatchEvent(new Event('input'));
      }
    }
  } catch {}
});
