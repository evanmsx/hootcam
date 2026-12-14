// HootCam Studio page: live status, sections, camera controls, PiP.

const $ = (id) => document.getElementById(id);

const stream = $('stream');
const veil = $('veil');
const veilText = $('veil-text');
const veilAction = $('veil-action');
const badge = $('badge');
const notice = $('notice');
const connDot = $('conn-dot');
const connText = $('conn-text');
const sectionTitle = $('section-title');

const chipCamera = $('chip-camera');
const chipFps = $('chip-fps');
const chipRes = $('chip-res');

const statFaces = $('stat-faces');
const statPose = $('stat-pose');
const statViewers = $('stat-viewers');
const statSource = $('stat-source');

const perfCapture = $('perf-capture');
const perfDetect = $('perf-detect');
const perfFrame = $('perf-frame');
const perfLate = $('perf-late');
const perfDropped = $('perf-dropped');
const perfCpu = $('perf-cpu');

const sourceSelect = $('camera-source');
const resolutionSelect = $('camera-resolution');
const fpsInput = $('camera-fps');
const applyButton = $('apply-camera');
const scanButton = $('scan-devices');
const cameraErrors = $('camera-errors');

const settingsSource = $('settings-source');
const settingsResolution = $('settings-resolution');
const settingsFps = $('settings-fps');
const settingsMedia = $('settings-media');
const settingsHost = $('settings-host');
const settingsLimits = $('settings-limits');

const pipVideo = $('pip-video');

const SECTION_TITLES = {
  home: 'Home',
  camera: 'Camera',
  effects: 'Effects',
  tracking: 'Tracking',
  ai: 'AI',
  gallery: 'Gallery',
  settings: 'Settings',
};

const state = {
  section: 'home',
  status: null,
  settings: null,
  devices: null,
  busy: false,
  pipTimer: null,
};

// ---------- small helpers ----------
function setText(element, value) {
  if (element && element.textContent !== value) {
    element.textContent = value;
  }
}

function setClass(element, name, on) {
  if (element) element.classList.toggle(name, Boolean(on));
}

function showNotice(message) {
  notice.textContent = message;
  notice.hidden = !message;
}

function showErrors(messages) {
  if (!messages || messages.length === 0) {
    cameraErrors.hidden = true;
    cameraErrors.textContent = '';
    return;
  }
  cameraErrors.textContent = messages.join(' ');
  cameraErrors.hidden = false;
}

async function api(path, options = {}) {
  const response = await fetch(path, { cache: 'no-store', ...options });
  if (!response.ok) {
    let details = null;
    try {
      const body = await response.json();
      details = body.errors || null;
    } catch (error) {
      details = null;
    }
    const failure = new Error(`Request failed: ${response.status}`);
    failure.details = details;
    throw failure;
  }
  return response.json();
}

// ---------- sections ----------
function setSection(name) {
  if (!SECTION_TITLES[name]) return;
  state.section = name;

  document.querySelectorAll('.nav-item').forEach((item) => {
    const active = item.dataset.section === name;
    if (active) {
      item.setAttribute('aria-current', 'page');
    } else {
      item.removeAttribute('aria-current');
    }
  });

  document.querySelectorAll('.inspector .panel').forEach((panel) => {
    panel.hidden = panel.id !== `panel-${name}`;
  });

  setText(sectionTitle, SECTION_TITLES[name]);
  if (window.location.hash !== `#${name}`) {
    history.replaceState(null, '', `#${name}`);
  }
}

document.querySelectorAll('.nav-item').forEach((item) => {
  item.addEventListener('click', () => setSection(item.dataset.section));
});

// ---------- status ----------
function sourceLabel(status) {
  if (!status) return '--';
  const source = String(status.source ?? '');
  if (status.source_kind === 'synthetic' || source === 'synthetic') return 'Test pattern';
  if (/^\d+$/.test(source)) return `Camera ${source}`;
  if (status.source_kind === 'file') return 'Video file';
  return source || '--';
}

function renderStatus(data) {
  state.status = data;
  const performance = data.performance || {};
  const running = Boolean(data.running);
  const error = data.error || '';

  setClass(connDot, 'live', running);
  setClass(connDot, 'down', Boolean(error));
  setText(connText, error ? 'Camera error' : running ? 'Connected' : 'Starting…');

  setText(chipCamera, running ? 'live' : error ? 'error' : 'starting');
  setClass(chipCamera, 'live', running);
  setClass(chipCamera, 'error', Boolean(error) && !running);

  const detectionFps = Number(performance.detection_fps || 0);
  setText(chipFps, detectionFps > 0 ? `${detectionFps.toFixed(1)} fps` : '-- fps');

  const size = Array.isArray(data.resolution) ? data.resolution : null;
  setText(chipRes, size ? `${size[0]}×${size[1]}` : '--');

  setText(statFaces, String(data.faces ?? 0));
  setText(statPose, data.pose ? 'detected' : 'none');
  setText(statViewers, String(data.viewers ?? 0));
  setText(statSource, sourceLabel(data));

  setText(perfCapture, `${Number(performance.capture_fps || 0).toFixed(1)} fps`);
  setText(perfDetect, `${detectionFps.toFixed(1)} fps`);
  setText(perfFrame, `${Number(performance.frame_ms || 0).toFixed(1)} ms`);
  setText(perfLate, String(performance.late_frames ?? 0));
  setText(perfDropped, `${Number(performance.dropped_fps || 0).toFixed(1)} fps`);
  setText(perfCpu, `${Number(performance.cpu_percent || 0).toFixed(1)} %`);

  if (error) {
    showVeil(error, 'error');
    showNotice(error);
    setText(badge, 'no camera');
    setClass(badge, 'error', true);
    setClass(badge, 'live', false);
  } else if (!running) {
    showVeil('Starting camera…', 'loading');
    showNotice('');
    setText(badge, 'starting');
    setClass(badge, 'error', false);
    setClass(badge, 'live', false);
  } else {
    hideVeil();
    showNotice('');
    setText(badge, 'live');
    setClass(badge, 'live', true);
    setClass(badge, 'error', false);
  }
}

function renderOffline() {
  state.status = null;
  setClass(connDot, 'live', false);
  setClass(connDot, 'down', true);
  setText(connText, 'Server offline');
  setText(chipCamera, 'offline');
  setClass(chipCamera, 'live', false);
  setClass(chipCamera, 'error', true);
  showNotice('Cannot reach the HootCam server. Is it running?');
  showVeil('Cannot reach the HootCam server.', 'error');
  setText(badge, 'offline');
  setClass(badge, 'error', true);
  setClass(badge, 'live', false);
}

function showVeil(message, kind) {
  veil.hidden = false;
  veilText.textContent = message;
  setClass(veil, 'error', kind === 'error');
  veilAction.hidden = kind !== 'error';
  setClass(veil.querySelector('.spinner'), 'hidden', kind === 'error');
}

function hideVeil() {
  veil.hidden = true;
}

async function refreshStatus() {
  try {
    renderStatus(await api('/status'));
  } catch (error) {
    renderOffline();
  }
}

// ---------- settings and devices ----------
function renderSettings(settings) {
  state.settings = settings;
  const [width, height] = settings.resolution;
  const [minFps, maxFps] = settings.fps_range;

  setText(settingsSource, settings.source === 'synthetic' ? 'Test pattern' : settings.source);
  setText(settingsResolution, `${width}×${height}`);
  setText(settingsFps, String(settings.fps));
  setText(settingsMedia, settings.media_dir || '--');
  setText(settingsHost, settings.host || '--');
  setText(
    settingsLimits,
    settings.allowed_resolutions.map(([w, h]) => `${w}×${h}`).join(', '),
  );

  resolutionSelect.replaceChildren();
  settings.allowed_resolutions.forEach(([w, h]) => {
    const option = document.createElement('option');
    option.value = `${w}x${h}`;
    option.textContent = `${w} × ${h}`;
    resolutionSelect.append(option);
  });
  resolutionSelect.value = `${width}x${height}`;

  fpsInput.min = String(minFps);
  fpsInput.max = String(maxFps);
  fpsInput.value = String(settings.fps);
}

function buildSourceOptions(devices) {
  const options = [];
  options.push({ value: 'synthetic', label: 'Test pattern (no camera)', disabled: false });

  (devices || []).forEach((device) => {
    options.push({
      value: String(device.index),
      label: device.available ? `Camera ${device.index}` : `Camera ${device.index} — not available`,
      disabled: !device.available,
    });
  });

  const current = state.settings ? String(state.settings.source) : '';
  const known = options.some((option) => option.value === current);
  if (current && !known) {
    options.unshift({
      value: current,
      label: 'Current source (set outside the page)',
      disabled: false,
      readonly: true,
    });
  }

  sourceSelect.replaceChildren();
  options.forEach((option) => {
    const element = document.createElement('option');
    element.value = option.value;
    element.textContent = option.label;
    element.disabled = option.disabled;
    if (option.readonly) element.dataset.readonly = '1';
    sourceSelect.append(element);
  });
  if (current) sourceSelect.value = current;
}

async function loadDevices(force = false) {
  scanButton.disabled = true;
  try {
    const data = await api(`/api/devices${force ? '?force=1' : ''}`);
    state.devices = data.devices;
    buildSourceOptions(data.devices);
  } catch (error) {
    showErrors(['Could not read the camera list. ' + (error.details || []).join(' ')]);
  } finally {
    scanButton.disabled = false;
  }
}

async function loadSettings() {
  try {
    renderSettings(await api('/api/settings'));
  } catch (error) {
    showErrors(['Could not read the settings.']);
  }
}

// ---------- camera apply ----------
function applyPayload() {
  if (!state.settings) return { source: 'synthetic' };

  const payload = {};
  const option = sourceSelect.selectedOptions[0];
  if (option && option.dataset.readonly !== '1') {
    payload.source = sourceSelect.value;
  }
  payload.resolution = resolutionSelect.value;

  const fps = Number(fpsInput.value);
  const [minFps, maxFps] = state.settings.fps_range;
  if (!Number.isInteger(fps) || fps < minFps || fps > maxFps) {
    return { error: `Frame rate must be a whole number from ${minFps} to ${maxFps}.` };
  }
  payload.fps = fps;
  return { payload };
}

async function applyCamera(overrides = null) {
  if (state.busy) return;
  showErrors([]);

  let payload = overrides;
  if (!payload) {
    const result = applyPayload();
    if (result.error) {
      showErrors([result.error]);
      return;
    }
    payload = result.payload;
  }

  state.busy = true;
  applyButton.disabled = true;
  applyButton.textContent = 'Applying…';
  try {
    const result = await api('/api/camera', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    renderSettings(result.settings);
    buildSourceOptions(state.devices);
    reloadStream();
    await refreshStatus();
  } catch (error) {
    showErrors(error.details || [error.message]);
  } finally {
    state.busy = false;
    applyButton.disabled = false;
    applyButton.textContent = 'Apply and restart camera';
  }
}

function reloadStream() {
  stream.src = `/video?t=${Date.now()}`;
}

// ---------- picture in picture ----------
function stopPictureInPicture() {
  if (state.pipTimer !== null) {
    clearInterval(state.pipTimer);
    state.pipTimer = null;
  }
}

async function togglePictureInPicture() {
  if (document.pictureInPictureElement) {
    await document.exitPictureInPicture();
    return;
  }

  if (!document.pictureInPictureEnabled) {
    showNotice('This browser does not support Picture-in-Picture.');
    return;
  }

  if (!stream.naturalWidth) {
    showNotice('Wait for the camera stream, then try Picture-in-Picture again.');
    return;
  }

  // An <img> cannot enter Picture-in-Picture, so draw it into a canvas and
  // play that canvas as a video stream.
  const canvas = document.createElement('canvas');
  const context = canvas.getContext('2d');
  canvas.width = stream.naturalWidth;
  canvas.height = stream.naturalHeight;
  state.pipTimer = setInterval(() => {
    context.drawImage(stream, 0, 0, canvas.width, canvas.height);
  }, 100);

  try {
    pipVideo.srcObject = canvas.captureStream(10);
    await pipVideo.play();
    await pipVideo.requestPictureInPicture();
  } catch (error) {
    stopPictureInPicture();
    pipVideo.srcObject = null;
    showNotice(`Picture-in-Picture failed: ${error.message}`);
  }
}

pipVideo.addEventListener('leavepictureinpicture', stopPictureInPicture);

// ---------- wiring ----------
$('apply-camera').addEventListener('click', () => applyCamera());
scanButton.addEventListener('click', () => loadDevices(true));
$('reload').addEventListener('click', reloadStream);
$('pip').addEventListener('click', togglePictureInPicture);
veilAction.addEventListener('click', () => applyCamera({ source: 'synthetic' }));

const initialSection = window.location.hash.replace('#', '');
setSection(SECTION_TITLES[initialSection] ? initialSection : 'home');

loadSettings().then(loadDevices);
refreshStatus();
setInterval(refreshStatus, 1000);
