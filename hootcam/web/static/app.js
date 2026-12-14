// HootCam Studio page. One script, no build step, no dependencies.

const $ = (id) => document.getElementById(id);

const VIEWS = {
  home: ["Home", "Live camera, performance and quick actions"],
  camera: ["Camera", "Device, resolution and frame rate"],
  effects: ["Effects", "Colour, mood and detail on the live picture"],
  tracking: ["Tracking", "Face boxes, pose and face mesh"],
  gallery: ["Gallery", "Your photos and recordings"],
  settings: ["Settings", "Storage, performance and appearance"],
  about: ["About", "Build details and known limits"],
};

const FX_SLIDERS = ["brightness", "contrast", "saturation", "temperature", "blur", "sharpen"];
const FX_TOGGLES = ["grayscale", "sepia", "mirror"];
const DEFAULT_EFFECTS = {
  enabled: true,
  brightness: 0,
  contrast: 0,
  saturation: 0,
  temperature: 0,
  blur: 0,
  sharpen: 0,
  grayscale: false,
  sepia: false,
  mirror: false,
};

const PRESETS = {
  original: { brightness: 0, contrast: 0, saturation: 0, temperature: 0, blur: 0, sharpen: 0, grayscale: false, sepia: false },
  vivid: { contrast: 18, saturation: 30, sharpen: 20, temperature: 0, brightness: 0, blur: 0, grayscale: false, sepia: false },
  warm: { temperature: 28, brightness: 6, saturation: 8, contrast: 0, sharpen: 0, blur: 0, grayscale: false, sepia: false },
  cool: { temperature: -28, contrast: 6, brightness: 0, saturation: 0, sharpen: 0, blur: 0, grayscale: false, sepia: false },
  mono: { grayscale: true, contrast: 12, brightness: 0, saturation: 0, temperature: 0, sharpen: 0, blur: 0, sepia: false },
  soft: { blur: 2, brightness: 8, saturation: -8, contrast: 0, temperature: 0, sharpen: 0, grayscale: false, sepia: false },
  cinema: { contrast: 22, saturation: -14, temperature: 8, brightness: 0, sharpen: 0, blur: 0, grayscale: false, sepia: false },
};

const state = {
  view: "home",
  status: null,
  settings: null,
  health: null,
  devices: [],
  effects: { ...DEFAULT_EFFECTS },
  tracking: null,
  filter: "all",
  items: [],
  busy: false,
  loadingMedia: false,
  pendingEffects: 0,
  recordStart: null,
  frames: -1,
  stalledSince: 0,
  streamRetries: 0,
  offline: false,
};

// ---------- helpers ----------
function setText(element, value) {
  if (element && element.textContent !== value) element.textContent = value;
}

function setHidden(element, hidden) {
  if (element && element.hidden !== hidden) element.hidden = hidden;
}

function setClass(element, name, on) {
  if (element) element.classList.toggle(name, Boolean(on));
}

function toast(message, kind = "") {
  const box = document.createElement("div");
  box.className = `toast ${kind}`.trim();
  box.textContent = message;
  $("toasts").append(box);
  const life = kind === "error" ? 6500 : 4200;
  window.setTimeout(() => {
    box.classList.add("leaving");
    window.setTimeout(() => box.remove(), 200);
  }, life);
}

async function api(path, options = {}) {
  const response = await fetch(path, { cache: "no-store", ...options });
  if (!response.ok) {
    let details = null;
    try {
      const body = await response.json();
      details = body && body.errors ? body.errors : null;
    } catch (error) {
      details = null;
    }
    const failure = new Error((details && details[0]) || `Request failed (${response.status})`);
    failure.details = details;
    failure.status = response.status;
    throw failure;
  }
  return response.json();
}

function postJson(path, body) {
  return api(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body || {}),
  });
}

function formatBytes(bytes) {
  const value = Number(bytes || 0);
  if (value < 1024) return `${value} B`;
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(0)} KB`;
  if (value < 1024 * 1024 * 1024) return `${(value / (1024 * 1024)).toFixed(1)} MB`;
  return `${(value / (1024 * 1024 * 1024)).toFixed(2)} GB`;
}

function formatDate(text) {
  const date = new Date(text);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleString(undefined, {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function formatClock(seconds) {
  const total = Math.max(0, Math.floor(seconds || 0));
  const minutes = Math.floor(total / 60);
  const rest = total % 60;
  return `${String(minutes).padStart(2, "0")}:${String(rest).padStart(2, "0")}`;
}

function paintRange(input) {
  if (!input) return;
  const min = Number(input.min || 0);
  const max = Number(input.max || 100);
  const value = Number(input.value || 0);
  const percent = max > min ? ((value - min) / (max - min)) * 100 : 0;
  input.style.setProperty("--fill", `${Math.max(0, Math.min(100, percent))}%`);
}

function sourceLabel(status) {
  if (!status) return "Camera";
  const source = String(status.source ?? "");
  if (status.source_kind === "synthetic" || source === "synthetic") return "Test pattern";
  if (status.source_kind === "file") return "Video file";
  if (/^\d+$/.test(source)) return `Camera ${source}`;
  return source || "Camera";
}

// ---------- navigation ----------
function setView(name) {
  if (!VIEWS[name]) return;
  state.view = name;

  document.querySelectorAll(".nav-item").forEach((item) => {
    if (item.dataset.view === name) item.setAttribute("aria-current", "page");
    else item.removeAttribute("aria-current");
  });

  document.querySelectorAll(".view").forEach((view) => {
    view.hidden = view.id !== `view-${name}`;
  });

  const [title, subtitle] = VIEWS[name];
  setText($("section-title"), title);
  setText($("section-sub"), subtitle);
  if (window.location.hash !== `#${name}`) {
    history.replaceState(null, "", `#${name}`);
  }

  if (name === "gallery") loadMedia();
  if (name === "about") loadHealth();
  if (name === "camera" && state.devices.length === 0) loadDevices(false);
}

document.querySelectorAll(".nav-item").forEach((item) => {
  item.addEventListener("click", () => setView(item.dataset.view));
});

document.querySelectorAll("[data-go]").forEach((item) => {
  item.addEventListener("click", () => setView(item.dataset.go));
});

// ---------- status ----------
function renderStatus(data) {
  state.status = data;
  state.offline = false;
  const performance = data.performance || {};
  const running = Boolean(data.running);
  const error = data.error || "";
  const size = Array.isArray(data.resolution) ? data.resolution : null;
  const fps = Number(performance.detection_fps || 0);

  setClass($("side-dot"), "live", running);
  setClass($("side-dot"), "down", Boolean(error));
  setText($("side-state"), error ? "Camera error" : running ? "Connected" : "Starting");
  setText($("side-source"), sourceLabel(data));
  setText($("side-res"), size ? `${size[0]}×${size[1]}` : "--");
  setText($("side-fps"), fps > 0 ? `${fps.toFixed(1)} fps` : "--");
  setText($("side-cpu"), `${Number(performance.cpu_percent || 0).toFixed(0)} %`);

  setText($("chip-live"), running ? "live" : error ? "error" : "starting");
  setClass($("chip-live"), "live", running);
  setClass($("chip-live"), "error", Boolean(error) && !running);
  setText($("chip-fps"), fps > 0 ? `${fps.toFixed(1)} fps` : "-- fps");
  setText($("chip-res"), size ? `${size[0]}×${size[1]}` : "--");
  setText($("chip-cpu"), `${Number(performance.cpu_percent || 0).toFixed(0)} % CPU`);

  setText($("perf-capture"), `${Number(performance.capture_fps || 0).toFixed(1)} fps`);
  setText($("perf-detect"), `detection ${fps.toFixed(1)} fps`);
  setText($("perf-frame"), `${Number(performance.frame_ms || 0).toFixed(1)} ms`);
  setText($("perf-late"), `${performance.late_frames ?? 0} late frames`);
  setText($("perf-cpu"), `${Number(performance.cpu_percent || 0).toFixed(1)} %`);
  setText($("perf-dropped"), `${Number(performance.dropped_fps || 0).toFixed(1)} fps dropped (est.)`);

  const faces = Number(data.faces || 0);
  setText($("home-faces"), `${faces} ${faces === 1 ? "face" : "faces"}`);
  setText($("home-pose"), data.pose ? "pose found" : "no pose");
  setText($("home-landmarks"), data.landmarks ? "mesh on" : "no mesh");

  setText($("track-faces"), String(faces));
  setText($("track-pose"), data.pose ? "detected" : "not detected");
  setText($("track-landmarks"), data.landmarks ? "detected" : "not detected");
  setText($("track-frame"), `${Number(performance.frame_ms || 0).toFixed(1)} ms`);

  setText($("camera-state"), error ? "Error" : running ? "Running" : "Starting");
  setText($("camera-reported"), size ? `${size[0]}×${size[1]}` : "--");
  setText($("camera-viewers"), String(data.viewers ?? 0));
  setText(
    $("stage-label"),
    `${sourceLabel(data)}${size ? ` · ${size[0]}×${size[1]}` : ""}${fps > 0 ? ` · ${fps.toFixed(0)} fps` : ""}`,
  );

  renderRecording(data.recording || { active: false });
  renderConnection(running, error);
  watchStream(data);
}

function renderConnection(running, error) {
  if (error) {
    setHidden($("veil"), false);
    setText($("veil-text"), error);
    setClass($("veil"), "error", true);
    setHidden($("veil-spinner"), true);
    setHidden($("veil-reconnect"), false);
    setHidden($("veil-action"), false);
    setText($("badge"), "no camera");
    setClass($("badge"), "error", true);
    setClass($("badge"), "live", false);
    return;
  }
  if (!running) {
    setHidden($("veil"), false);
    setText($("veil-text"), "Starting camera…");
    setClass($("veil"), "error", false);
    setHidden($("veil-spinner"), false);
    setHidden($("veil-reconnect"), true);
    setHidden($("veil-action"), true);
    setText($("badge"), "starting");
    setClass($("badge"), "error", false);
    setClass($("badge"), "live", false);
    return;
  }
  setHidden($("veil"), true);
  setText($("badge"), "live");
  setClass($("badge"), "live", true);
  setClass($("badge"), "error", false);
}

function renderOffline() {
  state.offline = true;
  state.status = null;
  setClass($("side-dot"), "live", false);
  setClass($("side-dot"), "down", true);
  setText($("side-state"), "Server offline");
  setText($("side-source"), "Cannot reach HootCam");
  setText($("chip-live"), "offline");
  setClass($("chip-live"), "live", false);
  setClass($("chip-live"), "error", true);
  setHidden($("veil"), false);
  setHidden($("veil-spinner"), true);
  setHidden($("veil-reconnect"), true);
  setHidden($("veil-action"), true);
  setClass($("veil"), "error", true);
  setText($("veil-text"), "Cannot reach the HootCam server. Is it still running?");
  setText($("badge"), "offline");
  setClass($("badge"), "error", true);
  setClass($("badge"), "live", false);
}

async function refreshStatus() {
  try {
    renderStatus(await api("/status"));
  } catch (error) {
    renderOffline();
  }
}

function watchStream(status) {
  const frames = Number(status.performance?.frames ?? 0);
  if (!status.running) {
    state.stalledSince = 0;
    return;
  }
  if (state.frames === frames) {
    if (!state.stalledSince) state.stalledSince = Date.now();
    else if (Date.now() - state.stalledSince > 4000 && state.streamRetries < 2) {
      state.streamRetries += 1;
      state.stalledSince = 0;
      reloadStream();
    }
  } else {
    state.frames = frames;
    state.stalledSince = 0;
    state.streamRetries = 0;
  }
}

// ---------- stream ----------
const stream = $("stream");

function reloadStream() {
  stream.src = `/video?t=${Date.now()}`;
}

stream.addEventListener("error", () => {
  if (state.offline) return;
  window.setTimeout(() => {
    if (!state.offline) reloadStream();
  }, 1500);
});

$("btn-mirror").addEventListener("click", () => toggleEffects({ mirror: !state.effects.mirror }));

$("btn-fit").addEventListener("click", () => {
  const settings = state.settings;
  if (!settings) return;
  const next = settings.appearance.preview_fit === "cover" ? "contain" : "cover";
  savePreferences({ appearance: { preview_fit: next } });
});

$("btn-fullscreen").addEventListener("click", () => {
  if (document.fullscreenElement) document.exitFullscreen();
  else if ($("stage").requestFullscreen) $("stage").requestFullscreen();
});

const pipVideo = $("pip-video");
let pipTimer = null;

function stopPictureInPicture() {
  if (pipTimer !== null) {
    clearInterval(pipTimer);
    pipTimer = null;
  }
}

async function togglePictureInPicture() {
  if (document.pictureInPictureElement) {
    await document.exitPictureInPicture();
    return;
  }
  if (!document.pictureInPictureEnabled) {
    toast("This browser does not support Picture-in-Picture.", "error");
    return;
  }
  if (!stream.naturalWidth) {
    toast("Wait for the camera picture, then try again.", "error");
    return;
  }

  const canvas = document.createElement("canvas");
  const context = canvas.getContext("2d");
  canvas.width = stream.naturalWidth;
  canvas.height = stream.naturalHeight;
  pipTimer = setInterval(() => context.drawImage(stream, 0, 0, canvas.width, canvas.height), 100);

  try {
    pipVideo.srcObject = canvas.captureStream(10);
    await pipVideo.play();
    await pipVideo.requestPictureInPicture();
  } catch (error) {
    stopPictureInPicture();
    pipVideo.srcObject = null;
    toast(`Picture-in-Picture failed: ${error.message}`, "error");
  }
}

pipVideo.addEventListener("leavepictureinpicture", stopPictureInPicture);
$("btn-pip").addEventListener("click", togglePictureInPicture);

// ---------- settings ----------
function renderSettings(settings) {
  state.settings = settings;
  const [width, height] = settings.resolution;

  renderEffects(settings.effects || DEFAULT_EFFECTS);
  renderTracking(settings.tracking || {});
  renderCameraSelect(settings);
  renderPreferences(settings);
}

function renderCameraSelect(settings) {
  const [width, height] = settings.resolution;
  const resolutionSelect = $("camera-resolution");
  resolutionSelect.replaceChildren();
  settings.allowed_resolutions.forEach(([w, h]) => {
    const option = document.createElement("option");
    option.value = `${w}x${h}`;
    option.textContent = `${w} × ${h}`;
    resolutionSelect.append(option);
  });
  resolutionSelect.value = `${width}x${height}`;

  const fpsInput = $("camera-fps");
  fpsInput.min = String(settings.fps_range[0]);
  fpsInput.max = String(settings.fps_range[1]);
  fpsInput.value = String(settings.fps);
}

function renderPreferences(settings) {
  const { appearance, performance, storage } = settings;
  if (document.activeElement !== $("media-dir")) $("media-dir").value = storage.media_dir;

  const idle = $("idle-timeout");
  idle.value = String(performance.idle_timeout);
  setText($("idle-timeout-value"), String(performance.idle_timeout));
  paintRange(idle);

  setText($("detection-size"), `${performance.detection_max_side} px`);
  $("preview-fit").value = appearance.preview_fit;
  $("reduce-motion").checked = Boolean(appearance.reduce_motion);

  stream.classList.toggle("fill", appearance.preview_fit === "cover");
  $("btn-fit").setAttribute("aria-pressed", appearance.preview_fit === "cover" ? "true" : "false");
  document.body.classList.toggle("reduce-motion", Boolean(appearance.reduce_motion));
  setText($("settings-version"), settings.version || "2.0");
  setText($("app-version"), `HootCam ${settings.version || "2.0"}`);
}

async function loadSettings() {
  try {
    renderSettings(await api("/api/settings"));
  } catch (error) {
    toast("Cannot read the settings from the server.", "error");
  }
}

// ---------- camera ----------
function buildSourceOptions(devices) {
  const select = $("camera-source");
  const current = state.settings ? String(state.settings.source) : "";
  const options = [{ value: "synthetic", label: "Test pattern (no camera)", disabled: false }];

  (devices || []).forEach((device) => {
    options.push({
      value: String(device.index),
      label: device.available ? `Camera ${device.index}` : `Camera ${device.index} — not available`,
      disabled: !device.available,
    });
  });

  if (current && !options.some((option) => option.value === current)) {
    options.unshift({ value: current, label: `Current source (${current})`, disabled: false });
  }

  select.replaceChildren();
  options.forEach((option) => {
    const element = document.createElement("option");
    element.value = option.value;
    element.textContent = option.label;
    element.disabled = option.disabled;
    select.append(element);
  });
  if (current) select.value = current;
}

async function loadDevices(force) {
  const button = $("scan-devices");
  button.disabled = true;
  button.textContent = "Scanning…";
  try {
    const data = await api(`/api/devices${force ? "?force=1" : ""}`);
    state.devices = data.devices || [];
    buildSourceOptions(state.devices);
    const available = state.devices.filter((device) => device.available).length;
    setText(
      $("device-hint"),
      available === 0
        ? "No camera answered. Close other apps that use it, then scan again."
        : `${available} camera${available === 1 ? "" : "s"} ready.`,
    );
  } catch (error) {
    setText($("device-hint"), error.message || "Could not read the camera list.");
  } finally {
    button.disabled = false;
    button.textContent = "Scan devices";
  }
}

function cameraPayload() {
  const settings = state.settings;
  if (!settings) return null;
  const payload = {};
  const source = $("camera-source").value;
  if (source) payload.source = source;
  payload.resolution = $("camera-resolution").value;

  const fps = Number($("camera-fps").value);
  if (!Number.isInteger(fps) || fps < settings.fps_range[0] || fps > settings.fps_range[1]) {
    showCameraErrors([
      `Frame rate must be a whole number from ${settings.fps_range[0]} to ${settings.fps_range[1]}.`,
    ]);
    return null;
  }
  payload.fps = fps;
  return payload;
}

function showCameraErrors(messages) {
  const box = $("camera-errors");
  if (!messages || messages.length === 0) {
    box.hidden = true;
    box.textContent = "";
    return;
  }
  box.textContent = messages.join(" ");
  box.hidden = false;
}

async function applyCamera(payload) {
  if (state.busy) return;
  const body = payload || cameraPayload();
  if (!body) return;

  const wasRecording = Boolean(state.status?.recording?.active);
  state.busy = true;
  const button = $("apply-camera");
  const label = button.textContent;
  button.disabled = true;
  button.textContent = "Applying…";
  showCameraErrors([]);

  try {
    const result = await postJson("/api/camera", body);
    renderSettings(result.settings);
    buildSourceOptions(state.devices);
    state.frames = -1;
    reloadStream();
    await refreshStatus();
    toast(wasRecording ? "Camera restarted. The recording was stopped." : "Camera restarted.", "success");
  } catch (error) {
    showCameraErrors(error.details || [error.message]);
  } finally {
    state.busy = false;
    button.disabled = false;
    button.textContent = label;
  }
}

$("apply-camera").addEventListener("click", () => applyCamera());
$("scan-devices").addEventListener("click", () => loadDevices(true));
$("reconnect-camera").addEventListener("click", () => applyCamera());
$("veil-reconnect").addEventListener("click", () => applyCamera());
$("veil-action").addEventListener("click", () => applyCamera({ source: "synthetic" }));

// ---------- effects ----------
function renderEffects(effects) {
  state.effects = { ...DEFAULT_EFFECTS, ...effects };
  const fx = state.effects;

  FX_SLIDERS.forEach((key) => {
    const input = $(`fx-${key}`);
    input.value = String(fx[key]);
    setText($(`fx-${key}-value`), String(fx[key]));
    paintRange(input);
    input.disabled = !fx.enabled;
  });

  FX_TOGGLES.forEach((key) => {
    const input = $(`fx-${key}`);
    input.checked = Boolean(fx[key]);
    input.disabled = !fx.enabled;
  });

  $("effects-enabled").checked = Boolean(fx.enabled);
  $("btn-mirror").setAttribute("aria-pressed", fx.mirror ? "true" : "false");
  $("btn-mirror").disabled = !fx.enabled;

  document.querySelectorAll(".preset").forEach((button) => {
    button.classList.toggle("active", presetMatches(button.dataset.preset, fx));
  });
}

function presetMatches(name, fx) {
  const preset = PRESETS[name];
  if (!preset) return false;
  return Object.keys(preset).every((key) => fx[key] === preset[key]);
}

async function sendEffects(patch) {
  state.pendingEffects += 1;
  try {
    const result = await postJson("/api/effects", patch);
    state.pendingEffects -= 1;
    renderEffects(result.effects);
  } catch (error) {
    state.pendingEffects -= 1;
    toast(error.details ? error.details.join(" ") : error.message, "error");
    loadSettings();
  }
}

function toggleEffects(patch) {
  const next = { ...state.effects, ...patch };
  renderEffects(next);
  sendEffects(patch);
}

FX_SLIDERS.forEach((key) => {
  const input = $(`fx-${key}`);
  input.addEventListener("input", () => {
    const value = Number(input.value);
    state.effects[key] = value;
    setText($(`fx-${key}-value`), String(value));
    paintRange(input);
    document.querySelectorAll(".preset").forEach((button) => {
      button.classList.toggle("active", presetMatches(button.dataset.preset, state.effects));
    });
  });
  input.addEventListener("change", () => sendEffects({ [key]: Number(input.value) }));
});

FX_TOGGLES.forEach((key) => {
  $(`fx-${key}`).addEventListener("change", (event) => {
    toggleEffects({ [key]: event.target.checked });
  });
});

$("effects-enabled").addEventListener("change", (event) => {
  toggleEffects({ enabled: event.target.checked });
});

document.querySelectorAll(".preset").forEach((button) => {
  button.addEventListener("click", () => {
    const preset = PRESETS[button.dataset.preset];
    if (!preset) return;
    const patch = { enabled: true };
    FX_SLIDERS.concat(FX_TOGGLES.filter((key) => key !== "mirror")).forEach((key) => {
      patch[key] = Object.prototype.hasOwnProperty.call(preset, key) ? preset[key] : DEFAULT_EFFECTS[key];
    });
    renderEffects({ ...state.effects, ...patch });
    sendEffects(patch);
  });
});

$("effects-reset").addEventListener("click", () => {
  const patch = { ...DEFAULT_EFFECTS };
  renderEffects(patch);
  sendEffects(patch);
});

// ---------- tracking ----------
function renderTracking(tracking) {
  state.tracking = tracking;
  const enabled = tracking.enabled !== false;
  $("tracking-enabled").checked = enabled;
  $("tracking-faces").checked = tracking.faces !== false;
  $("tracking-faces").disabled = !enabled;
  $("tracking-pose").checked = tracking.pose !== false;
  $("tracking-pose").disabled = !enabled;
  $("tracking-landmarks").checked = Boolean(tracking.landmarks);
  $("tracking-landmarks").disabled = !enabled;

  const confidence = Number(tracking.confidence ?? 0.5);
  $("tracking-confidence").value = String(confidence);
  setText($("tracking-confidence-value"), confidence.toFixed(2));
  paintRange($("tracking-confidence"));
  $("tracking-confidence").disabled = !enabled;

  $("tracking-model").value = String(tracking.model_complexity ?? 1);
  $("tracking-model").disabled = !enabled;
}

async function sendTracking(patch) {
  try {
    const result = await postJson("/api/tracking", patch);
    renderTracking(result.tracking);
  } catch (error) {
    toast(error.details ? error.details.join(" ") : error.message, "error");
    loadSettings();
  }
}

$("tracking-enabled").addEventListener("change", (event) => sendTracking({ enabled: event.target.checked }));
$("tracking-faces").addEventListener("change", (event) => sendTracking({ faces: event.target.checked }));
$("tracking-pose").addEventListener("change", (event) => sendTracking({ pose: event.target.checked }));
$("tracking-landmarks").addEventListener("change", (event) => sendTracking({ landmarks: event.target.checked }));
$("tracking-model").addEventListener("change", (event) => sendTracking({ model_complexity: Number(event.target.value) }));
$("tracking-confidence").addEventListener("input", (event) => {
  setText($("tracking-confidence-value"), Number(event.target.value).toFixed(2));
  paintRange(event.target);
});
$("tracking-confidence").addEventListener("change", (event) => sendTracking({ confidence: Number(event.target.value) }));

// ---------- snapshot and recording ----------
async function takeSnapshot() {
  const button = $("btn-snapshot");
  button.disabled = true;
  try {
    const result = await postJson("/api/snapshot");
    toast(`Snapshot saved: ${result.item.name}`, "success");
    loadRecent();
    if (state.view === "gallery") loadMedia();
  } catch (error) {
    toast(error.details ? error.details.join(" ") : error.message, "error");
  } finally {
    button.disabled = false;
  }
}

async function toggleRecording() {
  if (state.busy) return;
  const active = Boolean(state.status?.recording?.active);
  state.busy = true;
  $("btn-record").disabled = true;
  try {
    const result = await postJson("/api/recording", { action: active ? "stop" : "start" });
    const recording = result.recording || {};
    if (active) {
      toast(`Recording saved${recording.name ? `: ${recording.name}` : ""}`, "success");
      loadRecent();
      if (state.view === "gallery") loadMedia();
    } else {
      toast("Recording started. Video only, no audio.", "success");
    }
    state.status = { ...(state.status || {}), recording };
    renderRecording(recording);
    refreshStatus();
  } catch (error) {
    toast(error.details ? error.details.join(" ") : error.message, "error");
  } finally {
    state.busy = false;
    $("btn-record").disabled = false;
  }
}

function renderRecording(recording) {
  const active = Boolean(recording.active);
  const button = $("btn-record");
  button.classList.toggle("recording", active);
  setText($("record-label"), active ? "Stop" : "Record");
  setHidden($("rec-pill"), !active);

  if (active) {
    if (!state.recordStart) {
      state.recordStart = Date.now() - Number(recording.seconds || 0) * 1000;
    }
    setText($("rec-time"), formatClock((Date.now() - state.recordStart) / 1000));
  } else {
    state.recordStart = null;
    setText($("rec-time"), "00:00");
  }
}

$("btn-snapshot").addEventListener("click", takeSnapshot);
$("btn-record").addEventListener("click", toggleRecording);

setInterval(() => {
  if (state.recordStart) {
    const seconds = (Date.now() - state.recordStart) / 1000;
    setText($("rec-time"), formatClock(seconds));
    if (seconds > 1800) toast("Recording reached the 30 minute limit.", "error");
  }
}, 250);

// ---------- gallery ----------
async function loadMedia() {
  if (state.loadingMedia) return;
  state.loadingMedia = true;
  try {
    const data = await api("/api/media");
    state.items = data.items || [];
    renderGallery();
  } catch (error) {
    toast("Cannot read the media folder.", "error");
  } finally {
    state.loadingMedia = false;
  }
}

async function loadRecent() {
  try {
    const data = await api("/api/media");
    state.items = data.items || [];
    renderRecent();
  } catch (error) {
    /* recent captures are optional */
  }
}

function mediaElement(item) {
  const wrapper = document.createElement("button");
  wrapper.type = "button";
  wrapper.className = "tile-media";
  wrapper.title = item.kind === "video" ? "Play this recording" : "Open this photo";
  wrapper.addEventListener("click", () => openItem(item));

  const image = new Image();
  image.loading = "lazy";
  image.alt = "";
  image.src = `/api/media/${encodeURIComponent(item.name)}/thumb`;
  image.addEventListener("error", () => {
    image.remove();
    wrapper.style.background = "linear-gradient(140deg, #1b1b28, #101018)";
  });
  wrapper.append(image);

  const kind = document.createElement("span");
  kind.className = "tile-kind";
  kind.textContent = item.kind === "video" ? `Video${item.duration ? ` · ${formatClock(item.duration)}` : ""}` : "Photo";
  wrapper.append(kind);
  return wrapper;
}

function iconButton(label, path, action, extra = "") {
  const button = document.createElement("button");
  button.type = "button";
  button.className = `icon-button ${extra}`.trim();
  button.title = label;
  button.setAttribute("aria-label", label);
  button.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">${path}</svg>`;
  button.addEventListener("click", action);
  return button;
}

function renderGallery() {
  const grid = $("gallery-grid");
  const items = state.filter === "all" ? state.items : state.items.filter((item) => item.kind === state.filter);
  setText($("gallery-count"), String(state.items.length));
  setHidden($("gallery-empty"), items.length > 0);
  grid.replaceChildren();

  items.forEach((item) => {
    const tile = document.createElement("article");
    tile.className = "tile";
    tile.append(mediaElement(item));

    const body = document.createElement("div");
    body.className = "tile-body";

    const name = document.createElement("p");
    name.className = "tile-name";
    name.textContent = item.name;
    name.title = item.name;
    body.append(name);

    const meta = document.createElement("p");
    meta.className = "tile-meta";
    const parts = [formatBytes(item.bytes), formatDate(item.created)];
    if (item.width && item.height) parts.push(`${item.width}×${item.height}`);
    meta.textContent = parts.filter(Boolean).join(" · ");
    body.append(meta);

    const actions = document.createElement("div");
    actions.className = "tile-actions";
    actions.append(
      iconButton("Show in folder", '<path d="M3.5 7.5A2 2 0 0 1 5.5 5.5h4l2 2h7A2 2 0 0 1 20.5 9.5v7a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z"/>', () => revealItem(item)),
      iconButton("Delete", '<path d="M4.5 7h15M9.5 7V5.5h5V7M6.5 7l.8 12a1.5 1.5 0 0 0 1.5 1.4h6.4a1.5 1.5 0 0 0 1.5-1.4L17.5 7"/>', () => deleteItem(item), "delete"),
    );
    body.append(actions);
    tile.append(body);
    grid.append(tile);
  });
}

function renderRecent() {
  const grid = $("recent-grid");
  const items = state.items.slice(0, 4);
  setHidden($("recent-empty"), items.length > 0);
  grid.replaceChildren();

  items.forEach((item) => {
    const figure = document.createElement("figure");
    figure.title = item.name;
    const image = new Image();
    image.loading = "lazy";
    image.alt = "";
    image.src = `/api/media/${encodeURIComponent(item.name)}/thumb`;
    image.addEventListener("error", () => figure.remove());
    const caption = document.createElement("figcaption");
    caption.textContent = item.kind === "video" ? "Video" : "Photo";
    figure.append(image, caption);
    figure.addEventListener("click", () => openItem(item));
    grid.append(figure);
  });
}

function openItem(item) {
  if (item.kind === "video") {
    const dialog = $("player-dialog");
    const video = $("player-video");
    setText($("player-title"), item.name);
    setHidden($("player-note"), true);
    video.src = item.url;
    dialog.showModal();
    video.play().catch(() => {});

    const note = $("player-note");
    const showNote = () => {
      if (!dialog.open) return;
      setHidden(note, false);
      note.textContent = "This browser cannot play this file. Use Show in folder in the Gallery to open it in another player.";
    };
    video.addEventListener("error", showNote, { once: true });
    window.setTimeout(() => {
      if (video.readyState === 0) showNote();
    }, 2500);
    return;
  }
  window.open(item.url, "_blank", "noopener");
}

$("player-close").addEventListener("click", () => {
  const video = $("player-video");
  video.pause();
  video.removeAttribute("src");
  video.load();
  $("player-dialog").close();
});

$("player-dialog").addEventListener("close", () => {
  const video = $("player-video");
  video.pause();
  video.removeAttribute("src");
});

async function revealItem(item) {
  try {
    await postJson("/api/media/reveal", { name: item.name });
  } catch (error) {
    toast(error.message, "error");
  }
}

async function deleteItem(item) {
  const confirmed = await confirmAction(
    "Delete this file?",
    `${item.name} will be removed from the media folder. This cannot be undone.`,
  );
  if (!confirmed) return;
  try {
    await api(`/api/media/${encodeURIComponent(item.name)}`, { method: "DELETE" });
    toast("File deleted.", "success");
    loadMedia();
    loadRecent();
  } catch (error) {
    toast(error.message, "error");
  }
}

document.querySelectorAll(".filter").forEach((button) => {
  button.addEventListener("click", () => {
    state.filter = button.dataset.filter;
    document.querySelectorAll(".filter").forEach((other) => {
      other.classList.toggle("active", other === button);
    });
    renderGallery();
  });
});

$("gallery-refresh").addEventListener("click", loadMedia);
$("gallery-folder").addEventListener("click", revealFolder);
$("open-media-folder").addEventListener("click", revealFolder);

async function revealFolder() {
  try {
    await postJson("/api/media/reveal", {});
  } catch (error) {
    toast(error.message, "error");
  }
}

// ---------- preferences ----------
async function savePreferences(patch) {
  try {
    const result = await postJson("/api/preferences", patch);
    renderPreferences({ ...state.settings, ...result.preferences });
    toast("Settings saved.", "success");
  } catch (error) {
    toast(error.details ? error.details.join(" ") : error.message, "error");
    if (state.settings) renderPreferences(state.settings);
  }
}

$("idle-timeout").addEventListener("input", (event) => {
  setText($("idle-timeout-value"), event.target.value);
  paintRange(event.target);
});
$("idle-timeout").addEventListener("change", (event) => {
  savePreferences({ performance: { idle_timeout: Number(event.target.value) } });
});
$("preview-fit").addEventListener("change", (event) => {
  savePreferences({ appearance: { preview_fit: event.target.value } });
});
$("reduce-motion").addEventListener("change", (event) => {
  savePreferences({ appearance: { reduce_motion: event.target.checked } });
});
$("save-storage").addEventListener("click", () => {
  savePreferences({ storage: { media_dir: $("media-dir").value.trim() } });
});

$("reset-settings").addEventListener("click", async () => {
  const confirmed = await confirmAction(
    "Restore the defaults?",
    "Effects, tracking, appearance and the idle timeout go back to their default values. Your files stay.",
    "Restore",
  );
  if (!confirmed) return;
  try {
    const result = await postJson("/api/settings/reset");
    renderSettings(result.settings);
    toast("Defaults restored.", "success");
  } catch (error) {
    toast(error.message, "error");
  }
});

// ---------- about ----------
async function loadHealth() {
  try {
    const health = await api("/api/health");
    state.health = health;
    setText($("about-version"), health.version);
    setText($("about-python"), health.python);
    setText($("about-platform"), health.platform);
    setText($("about-opencv"), health.packages.opencv);
    setText($("about-mediapipe"), health.packages.mediapipe);
    setText($("about-uptime"), formatClock(health.uptime_seconds));
    setText($("about-settings"), health.settings_file);
  } catch (error) {
    setText($("about-python"), "Server not reachable");
  }
}

// ---------- confirm ----------
function confirmAction(title, text, okLabel = "Delete") {
  return new Promise((resolve) => {
    const dialog = $("confirm-dialog");
    setText($("confirm-title"), title);
    setText($("confirm-text"), text);
    setText($("confirm-ok"), okLabel);

    const finish = (value) => {
      $("confirm-ok").onclick = null;
      $("confirm-cancel").onclick = null;
      dialog.oncancel = null;
      if (dialog.open) dialog.close();
      resolve(value);
    };

    $("confirm-ok").onclick = () => finish(true);
    $("confirm-cancel").onclick = () => finish(false);
    dialog.oncancel = (event) => {
      event.preventDefault();
      finish(false);
    };
    dialog.showModal();
  });
}

// ---------- keyboard ----------
const VIEW_KEYS = ["home", "camera", "effects", "tracking", "gallery", "settings", "about"];

document.addEventListener("keydown", (event) => {
  const target = event.target;
  const typing = target instanceof HTMLElement && ["INPUT", "SELECT", "TEXTAREA"].includes(target.tagName);
  if (typing || event.metaKey || event.ctrlKey || event.altKey) return;
  if (document.querySelector("dialog[open]")) return;

  const key = event.key.toLowerCase();
  if (key >= "1" && key <= "7") {
    setView(VIEW_KEYS[Number(key) - 1]);
    return;
  }
  if (key === "s") {
    event.preventDefault();
    takeSnapshot();
  } else if (key === "r") {
    event.preventDefault();
    toggleRecording();
  } else if (key === "e") {
    event.preventDefault();
    toggleEffects({ enabled: !state.effects.enabled });
  } else if (key === "m") {
    event.preventDefault();
    toggleEffects({ mirror: !state.effects.mirror });
  } else if (key === "f") {
    event.preventDefault();
    $("btn-fullscreen").click();
  }
});

// ---------- start ----------
const initial = window.location.hash.replace("#", "");
setView(VIEWS[initial] ? initial : "home");

// Do not probe cameras on load: the live capture owns the device. The scan
// runs when the Camera page is opened, or when Scan devices is pressed.
loadSettings().then(loadRecent);

refreshStatus();
setInterval(refreshStatus, 1000);
