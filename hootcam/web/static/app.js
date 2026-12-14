// HootCam — Night Studio. One script, no build step, no dependencies.

const $ = (id) => document.getElementById(id);

const VIEWS = {
  studio: ["Night studio", "Studio", "The room, the light and the moment."],
  camera: ["The eye", "Camera", "Device, resolution and frame rate."],
  plumage: ["The look", "Plumage", "Named looks that arrive like a dimmer."],
  perch: ["The frame", "Perch", "A quiet coach for how you sit in the picture."],
  gallery: ["The keepsakes", "Gallery", "Photos, recordings and kept moments."],
  settings: ["The house", "Settings", "Storage, performance and appearance."],
  about: ["The bird", "About", "What HootCam is, and what it is not."],
};

const FX_SLIDERS = ["brightness", "contrast", "saturation", "temperature", "lift", "vignette", "grain", "blur", "sharpen"];
const FX_TOGGLES = ["grayscale", "sepia", "mirror"];

const state = {
  view: "studio",
  status: null,
  settings: null,
  health: null,
  devices: [],
  looks: [],
  effects: null,
  tracking: null,
  filter: "all",
  items: [],
  roost: [],
  kept: new Set(),
  perch: { present: false, state: "empty", hint: "", box: null },
  coach: localStorage.getItem("hootcam.perch") !== "0",
  grid: localStorage.getItem("hootcam.perchGrid") === "1",
  ring: null,
  hint: "",
  busy: false,
  loadingMedia: false,
  recordStart: null,
  frames: -1,
  stalledSince: 0,
  streamRetries: 0,
  offline: false,
  roostTimer: null,
};

// ---------- small helpers ----------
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
  window.setTimeout(() => {
    box.classList.add("leaving");
    window.setTimeout(() => box.remove(), 200);
  }, kind === "error" ? 6500 : 4200);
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
  return date.toLocaleString(undefined, { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
}

function formatClock(seconds) {
  const total = Math.max(0, Math.floor(seconds || 0));
  return `${String(Math.floor(total / 60)).padStart(2, "0")}:${String(total % 60).padStart(2, "0")}`;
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

function lookName(id) {
  if (id === "custom") return "Custom";
  const found = state.looks.find((look) => look.id === id);
  return found ? found.name : "Bare";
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

  const [kicker, title, subtitle] = VIEWS[name];
  setText($("section-kicker"), kicker);
  setText($("section-title"), title);
  setText($("section-sub"), subtitle);
  if (window.location.hash !== `#${name}`) history.replaceState(null, "", `#${name}`);

  if (name === "gallery") loadMedia();
  if (name === "about") loadHealth();
  if (name === "studio") loadRoost();
  if (name === "camera" && state.devices.length === 0) loadDevices(false);
}

document.querySelectorAll(".nav-item").forEach((item) => {
  item.addEventListener("click", () => setView(item.dataset.view));
});

document.querySelectorAll("[data-go]").forEach((item) => {
  item.addEventListener("click", () => setView(item.dataset.go));
});

// ---------- camera state ----------
function renderStatus(data) {
  state.status = data;
  state.offline = false;
  const performance = data.performance || {};
  const running = Boolean(data.running);
  const error = data.error || "";
  const size = Array.isArray(data.resolution) ? data.resolution : null;
  const fps = Number(performance.detection_fps || 0);
  const light = Math.max(0, Math.min(100, Math.round((Number(data.brightness || 0) / 255) * 100)));

  setClass($("side-dot"), "live", running);
  setClass($("side-dot"), "down", Boolean(error));
  setText($("side-state"), error ? "Camera lost" : running ? "Listening" : "Waking");
  setText($("side-source"), sourceLabel(data));
  setText($("side-look"), lookName(data.look || "bare"));
  setText($("side-res"), size ? `${size[0]}×${size[1]}` : "--");
  setText($("side-fps"), fps > 0 ? `${fps.toFixed(1)} fps` : "--");
  setText($("side-cpu"), `${Number(performance.cpu_percent || 0).toFixed(0)} %`);

  setText($("light-value"), `${light} %`);
  $("light-fill").style.width = `${light}%`;

  setText($("chip-live"), running ? "live" : error ? "error" : "waking");
  setClass($("chip-live"), "live", running);
  setClass($("chip-live"), "error", Boolean(error) && !running);
  setText($("chip-fps"), fps > 0 ? `${fps.toFixed(1)} fps` : "-- fps");
  setText($("chip-res"), size ? `${size[0]}×${size[1]}` : "--");
  setText($("chip-cpu"), `${Number(performance.cpu_percent || 0).toFixed(0)} % CPU`);
  setText($("chip-light"), `light ${light} %`);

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

  setText($("camera-state"), error ? "Error" : running ? "Running" : "Waking");
  setText($("camera-reported"), size ? `${size[0]}×${size[1]}` : "--");
  setText($("camera-viewers"), String(data.viewers ?? 0));
  setText($("stage-label"), `${sourceLabel(data)}${size ? ` · ${size[0]}×${size[1]}` : ""}${fps > 0 ? ` · ${fps.toFixed(0)} fps` : ""}`);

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
    setText($("veil-text"), "Waking the camera…");
    setClass($("veil"), "error", false);
    setHidden($("veil-spinner"), false);
    setHidden($("veil-reconnect"), true);
    setHidden($("veil-action"), true);
    setText($("badge"), "waking");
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

// ---------- stream and stage ----------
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

$("btn-mirror").addEventListener("click", () => toggleEffects({ mirror: !state.effects?.mirror }));

$("btn-fit").addEventListener("click", () => {
  if (!state.settings) return;
  const next = state.settings.appearance.preview_fit === "cover" ? "contain" : "cover";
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
  if (!document.pictureInPictureEnabled) return toast("This browser does not support Picture-in-Picture.", "error");
  if (!stream.naturalWidth) return toast("Wait for the picture, then try again.", "error");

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
  state.looks = settings.looks || [];
  renderEffects(settings.effects || {});
  renderTracking(settings.tracking || {});
  renderLookCards();
  renderCameraSelect(settings);
  renderPreferences(settings);
}

function renderCameraSelect(settings) {
  const [width, height] = settings.resolution;
  const select = $("camera-resolution");
  select.replaceChildren();
  settings.allowed_resolutions.forEach(([w, h]) => {
    const option = document.createElement("option");
    option.value = `${w}x${h}`;
    option.textContent = `${w} × ${h}`;
    select.append(option);
  });
  select.value = `${width}x${height}`;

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
  setText($("settings-version"), settings.version || "2.1");
  setText($("app-version"), `HootCam ${settings.version || "2.1"}`);
}

async function loadSettings() {
  try {
    renderSettings(await api("/api/settings"));
  } catch (error) {
    toast("Cannot read the settings from the server.", "error");
  }
}

// ---------- plumage ----------
function renderLookCards() {
  const grid = $("look-cards");
  grid.replaceChildren();
  state.looks.forEach((look) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "look-card";
    button.dataset.look = look.id;
    button.setAttribute("aria-pressed", state.effects?.look === look.id ? "true" : "false");

    const swatch = document.createElement("span");
    swatch.className = "look-swatch";
    swatch.style.background = `linear-gradient(150deg, ${look.swatch[0]}, ${look.swatch[1]})`;

    const name = document.createElement("span");
    name.className = "look-name";
    name.textContent = look.name;

    const tagline = document.createElement("span");
    tagline.className = "look-tagline";
    tagline.textContent = look.tagline;

    button.append(swatch, name, tagline);

    if (state.effects?.look === look.id) {
      const dot = document.createElement("span");
      dot.className = "look-current";
      button.append(dot);
    }

    button.addEventListener("click", () => applyLook(look.id));
    grid.append(button);
  });
}

async function applyLook(id) {
  try {
    const result = await postJson("/api/effects", { look: id });
    renderEffects(result.effects);
    renderLookCards();
    setText($("side-look"), lookName(result.effects.look));
    toast(`${lookName(id)} settles in.`, "success");
  } catch (error) {
    toast(error.message, "error");
  }
}

function renderEffects(effects) {
  state.effects = effects;
  FX_SLIDERS.forEach((key) => {
    const input = $(`fx-${key}`);
    input.value = String(effects[key] ?? 0);
    setText($(`fx-${key}-value`), String(effects[key] ?? 0));
    paintRange(input);
    input.disabled = !effects.enabled;
  });
  FX_TOGGLES.forEach((key) => {
    const input = $(`fx-${key}`);
    input.checked = Boolean(effects[key]);
    input.disabled = !effects.enabled;
  });
  $("effects-enabled").checked = Boolean(effects.enabled);
  $("btn-mirror").setAttribute("aria-pressed", effects.mirror ? "true" : "false");
  $("btn-mirror").disabled = !effects.enabled;
  document.querySelectorAll(".look-card").forEach((card) => {
    card.setAttribute("aria-pressed", effects.look === card.dataset.look ? "true" : "false");
  });
}

async function sendEffects(patch) {
  try {
    const result = await postJson("/api/effects", patch);
    renderEffects(result.effects);
    renderLookCards();
  } catch (error) {
    toast(error.details ? error.details.join(" ") : error.message, "error");
    loadSettings();
  }
}

function toggleEffects(patch) {
  renderEffects({ ...state.effects, ...patch });
  sendEffects(patch);
}

FX_SLIDERS.forEach((key) => {
  const input = $(`fx-${key}`);
  input.addEventListener("input", () => {
    state.effects[key] = Number(input.value);
    setText($(`fx-${key}-value`), input.value);
    paintRange(input);
  });
  input.addEventListener("change", () => sendEffects({ [key]: Number(input.value) }));
});

FX_TOGGLES.forEach((key) => {
  $(`fx-${key}`).addEventListener("change", (event) => toggleEffects({ [key]: event.target.checked }));
});

$("effects-enabled").addEventListener("change", (event) => toggleEffects({ enabled: event.target.checked }));
$("effects-reset").addEventListener("click", () => applyLook("bare"));

function nextLook() {
  if (!state.looks.length) return;
  const index = state.looks.findIndex((look) => look.id === state.effects?.look);
  const next = state.looks[(index + 1) % state.looks.length];
  applyLook(next.id);
}

// ---------- perch ----------
function setCoach(on) {
  state.coach = on;
  localStorage.setItem("hootcam.perch", on ? "1" : "0");
  $("perch-enabled").checked = on;
  setHidden($("perch-chip"), !on);
  if (!on) clearRing();
}

function setGrid(on) {
  state.grid = on;
  localStorage.setItem("hootcam.perchGrid", on ? "1" : "0");
  $("perch-grid").checked = on;
}

$("perch-enabled").addEventListener("change", (event) => setCoach(event.target.checked));
$("perch-grid").addEventListener("change", (event) => setGrid(event.target.checked));

async function pollPerch() {
  if (!state.coach || document.hidden) return;
  try {
    const perch = await api("/api/perch");
    state.perch = perch;
    const chip = $("perch-chip");
    setHidden(chip, false);
    if (perch.hint && perch.hint !== state.hint) {
      state.hint = perch.hint;
      setText(chip, perch.hint);
      setText($("perch-hint"), perch.hint);
      $("perch-state").dataset.state = perch.state || "empty";
      setClass(chip, "good", perch.state === "good");
    }
  } catch (error) {
    /* the coach stays quiet when the server is busy */
  }
}

const overlay = $("overlay");

function stageImageRect() {
  const stage = $("stage").getBoundingClientRect();
  const width = stage.width;
  const height = stage.height;
  const naturalWidth = stream.naturalWidth || 16;
  const naturalHeight = stream.naturalHeight || 9;
  const fill = stream.classList.contains("fill");
  const scale = fill
    ? Math.max(width / naturalWidth, height / naturalHeight)
    : Math.min(width / naturalWidth, height / naturalHeight);
  const drawnWidth = naturalWidth * scale;
  const drawnHeight = naturalHeight * scale;
  return {
    x: (width - drawnWidth) / 2,
    y: (height - drawnHeight) / 2,
    width: drawnWidth,
    height: drawnHeight,
  };
}

function clearRing() {
  state.ring = null;
}

function drawOverlay() {
  const stage = $("stage");
  const rect = stage.getBoundingClientRect();
  if (!rect.width || stage.hidden) {
    requestAnimationFrame(drawOverlay);
    return;
  }

  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const pixelWidth = Math.round(rect.width * dpr);
  const pixelHeight = Math.round(rect.height * dpr);
  if (overlay.width !== pixelWidth || overlay.height !== pixelHeight) {
    overlay.width = pixelWidth;
    overlay.height = pixelHeight;
    overlay.style.width = `${rect.width}px`;
    overlay.style.height = `${rect.height}px`;
  }

  const context = overlay.getContext("2d");
  context.setTransform(dpr, 0, 0, dpr, 0, 0);
  context.clearRect(0, 0, rect.width, rect.height);

  const image = stageImageRect();

  if (state.grid) {
    context.strokeStyle = "rgba(245, 239, 228, 0.16)";
    context.lineWidth = 1;
    for (let step = 1; step < 3; step += 1) {
      const x = image.x + (image.width * step) / 3;
      const y = image.y + (image.height * step) / 3;
      context.beginPath();
      context.moveTo(x, image.y);
      context.lineTo(x, image.y + image.height);
      context.moveTo(image.x, y);
      context.lineTo(image.x + image.width, y);
      context.stroke();
    }
  }

  const box = state.coach ? state.perch.box : null;
  if (box) {
    const target = {
      x: image.x + box[0] * image.width,
      y: image.y + box[1] * image.height,
      width: box[2] * image.width,
      height: box[3] * image.height,
    };
    if (!state.ring) state.ring = { ...target };
    const speed = 0.22;
    state.ring.x += (target.x - state.ring.x) * speed;
    state.ring.y += (target.y - state.ring.y) * speed;
    state.ring.width += (target.width - state.ring.width) * speed;
    state.ring.height += (target.height - state.ring.height) * speed;

    const good = state.perch.state === "good";
    context.strokeStyle = good ? "rgba(159, 216, 207, 0.85)" : "rgba(232, 148, 90, 0.85)";
    context.lineWidth = 1.6;
    context.setLineDash([5, 5]);
    context.beginPath();
    context.ellipse(
      state.ring.x + state.ring.width / 2,
      state.ring.y + state.ring.height / 2,
      Math.max(12, state.ring.width * 0.66),
      Math.max(16, state.ring.height * 0.72),
      0,
      0,
      Math.PI * 2,
    );
    context.stroke();
    context.setLineDash([]);

    context.fillStyle = good ? "#9fd8cf" : "#e8945a";
    context.beginPath();
    context.arc(state.ring.x + state.ring.width / 2, state.ring.y - 6, 2.2, 0, Math.PI * 2);
    context.fill();
  } else {
    state.ring = null;
  }

  requestAnimationFrame(drawOverlay);
}

requestAnimationFrame(drawOverlay);

// ---------- roost ----------
function drawLightGraph(items) {
  const canvas = $("roost-light");
  const rect = canvas.getBoundingClientRect();
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const width = Math.max(120, rect.width);
  const height = 46;
  canvas.width = Math.round(width * dpr);
  canvas.height = Math.round(height * dpr);
  const context = canvas.getContext("2d");
  context.setTransform(dpr, 0, 0, dpr, 0, 0);
  context.clearRect(0, 0, width, height);

  if (items.length < 2) return;

  const values = items.map((item) => Math.max(0, Math.min(255, Number(item.brightness || 0))));
  const step = width / (values.length - 1);
  const point = (value, index) => [index * step, height - 4 - (value / 255) * (height - 10)];

  const gradient = context.createLinearGradient(0, 0, 0, height);
  gradient.addColorStop(0, "rgba(232, 148, 90, 0.35)");
  gradient.addColorStop(1, "rgba(232, 148, 90, 0)");

  context.beginPath();
  context.moveTo(0, height);
  values.forEach((value, index) => {
    const [x, y] = point(value, index);
    context.lineTo(x, y);
  });
  context.lineTo(width, height);
  context.closePath();
  context.fillStyle = gradient;
  context.fill();

  context.beginPath();
  values.forEach((value, index) => {
    const [x, y] = point(value, index);
    if (index === 0) context.moveTo(x, y);
    else context.lineTo(x, y);
  });
  context.strokeStyle = "rgba(232, 148, 90, 0.9)";
  context.lineWidth = 1.4;
  context.stroke();

  const withFaces = items.filter((item) => Number(item.faces || 0) > 0).length;
  if (withFaces) {
    context.fillStyle = "rgba(159, 216, 207, 0.8)";
    items.forEach((item, index) => {
      if (Number(item.faces || 0) > 0) {
        const [x] = point(values[index], index);
        context.fillRect(x - 0.6, height - 8, 1.4, 5);
      }
    });
  }
}

function renderRoost(items) {
  state.roost = items;
  setText($("roost-count"), String(items.length));
  setHidden($("roost-empty"), items.length > 0);
  drawLightGraph(items);

  const strip = $("roost-strip");
  strip.replaceChildren();
  items.forEach((item) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = `roost-frame${state.kept.has(item.id) ? " kept" : ""}`.trim();
    button.title = new Date(item.time * 1000).toLocaleTimeString();

    const image = new Image();
    image.loading = "lazy";
    image.alt = "";
    image.src = `/api/roost/${item.id}`;

    const stamp = document.createElement("span");
    const date = new Date(item.time * 1000);
    stamp.textContent = date.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });

    button.append(image, stamp);
    button.addEventListener("click", () => openMoment(item));
    strip.append(button);
  });

  if (items.length) {
    const first = items[0].time;
    const minutes = Math.max(1, Math.round((items[items.length - 1].time - first) / 60));
    setText($("roost-age"), `${minutes} min kept`);
  } else {
    setText($("roost-age"), "last few minutes");
  }
}

async function loadRoost() {
  try {
    const data = await api("/api/roost");
    renderRoost(data.items || []);
  } catch (error) {
    /* the roost is optional; stay quiet */
  }
}

let momentItem = null;

function openMoment(item) {
  momentItem = item;
  const dialog = $("moment-dialog");
  setText($("moment-title"), new Date(item.time * 1000).toLocaleTimeString());
  $("moment-image").src = `/api/roost/${item.id}?full=1`;
  setText(
    $("moment-meta"),
    `light ${Math.round((Number(item.brightness || 0) / 255) * 100)}% · ${item.faces || 0} face${item.faces === 1 ? "" : "s"}`,
  );
  setHidden($("moment-keep"), false);
  dialog.showModal();
}

$("moment-close").addEventListener("click", () => $("moment-dialog").close());
$("moment-dismiss").addEventListener("click", () => $("moment-dialog").close());

$("moment-keep").addEventListener("click", async () => {
  if (!momentItem) return;
  try {
    const result = await postJson(`/api/roost/${momentItem.id}/keep`);
    state.kept.add(momentItem.id);
    toast(`Kept: ${result.item.name}`, "success");
    $("moment-dialog").close();
    loadRoost();
    loadMedia();
  } catch (error) {
    toast(error.message, "error");
  }
});

setInterval(() => {
  if (state.view === "studio" && !document.hidden) loadRoost();
}, 10000);

// ---------- snapshot and recording ----------
async function takeSnapshot() {
  const button = $("btn-snapshot");
  button.disabled = true;
  try {
    const result = await postJson("/api/snapshot");
    toast(`Snapshot saved: ${result.item.name}`, "success");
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
    if (!state.recordStart) state.recordStart = Date.now() - Number(recording.seconds || 0) * 1000;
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

// ---------- camera ----------
function buildSourceOptions(devices) {
  const select = $("camera-source");
  const current = state.settings ? String(state.settings.source) : "";
  const options = [{ value: "synthetic", label: "Test pattern (no camera)", disabled: false }];

  (devices || []).forEach((device) => {
    options.push({
      value: String(device.index),
      label: device.available ? `Camera ${device.index}${device.active ? " (live)" : ""}` : `Camera ${device.index} — not available`,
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
      available === 0 ? "No camera answered. Close other apps that use it, then scan again." : `${available} camera${available === 1 ? "" : "s"} ready.`,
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
    showCameraErrors([`Frame rate must be a whole number from ${settings.fps_range[0]} to ${settings.fps_range[1]}.`]);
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
    wrapper.style.background = "linear-gradient(140deg, #211e29, #111015)";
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

async function revealItem(item) {
  try {
    await postJson("/api/media/reveal", { name: item.name });
  } catch (error) {
    toast(error.message, "error");
  }
}

async function deleteItem(item) {
  const confirmed = await confirmAction("Delete this file?", `${item.name} will be removed from the media folder. This cannot be undone.`);
  if (!confirmed) return;
  try {
    await api(`/api/media/${encodeURIComponent(item.name)}`, { method: "DELETE" });
    toast("File deleted.", "success");
    loadMedia();
  } catch (error) {
    toast(error.message, "error");
  }
}

document.querySelectorAll(".filter").forEach((button) => {
  button.addEventListener("click", () => {
    state.filter = button.dataset.filter;
    document.querySelectorAll(".filter").forEach((other) => other.classList.toggle("active", other === button));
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
    toast("Saved.", "success");
  } catch (error) {
    toast(error.details ? error.details.join(" ") : error.message, "error");
    if (state.settings) renderPreferences(state.settings);
  }
}

$("idle-timeout").addEventListener("input", (event) => {
  setText($("idle-timeout-value"), event.target.value);
  paintRange(event.target);
});
$("idle-timeout").addEventListener("change", (event) => savePreferences({ performance: { idle_timeout: Number(event.target.value) } }));
$("preview-fit").addEventListener("change", (event) => savePreferences({ appearance: { preview_fit: event.target.value } }));
$("reduce-motion").addEventListener("change", (event) => savePreferences({ appearance: { reduce_motion: event.target.checked } }));
$("save-storage").addEventListener("click", () => savePreferences({ storage: { media_dir: $("media-dir").value.trim() } }));

$("reset-settings").addEventListener("click", async () => {
  const confirmed = await confirmAction(
    "Restore the defaults?",
    "The plumage, detection, appearance and the idle timeout go back to their default values. Your files stay.",
    "Restore",
  );
  if (!confirmed) return;
  try {
    const result = await postJson("/api/settings/reset");
    renderSettings(result.settings);
    renderLookCards();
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
const VIEW_KEYS = ["studio", "camera", "plumage", "perch", "gallery", "settings", "about"];

document.addEventListener("keydown", (event) => {
  const target = event.target;
  const typing = target instanceof HTMLElement && ["INPUT", "SELECT", "TEXTAREA"].includes(target.tagName);
  if (typing || event.metaKey || event.ctrlKey || event.altKey) return;
  if (document.querySelector("dialog[open]")) return;

  const key = event.key.toLowerCase();
  if (key >= "1" && key <= "7") return setView(VIEW_KEYS[Number(key) - 1]);
  if (key === "s") return (event.preventDefault(), takeSnapshot());
  if (key === "r") return (event.preventDefault(), toggleRecording());
  if (key === "e") return (event.preventDefault(), toggleEffects({ enabled: !state.effects?.enabled }));
  if (key === "m") return (event.preventDefault(), toggleEffects({ mirror: !state.effects?.mirror }));
  if (key === "p") return (event.preventDefault(), nextLook());
  if (key === "c") return (event.preventDefault(), setCoach(!state.coach));
  if (key === "f") return (event.preventDefault(), $("btn-fullscreen").click());
});

// ---------- start ----------
setGrid(state.grid);
setCoach(state.coach);

const initial = window.location.hash.replace("#", "");
setView(VIEWS[initial] ? initial : "studio");

loadSettings().then(loadRoost);
refreshStatus();
setInterval(refreshStatus, 1000);
setInterval(pollPerch, 220);
setInterval(() => {
  if (state.view === "studio" && !document.hidden) loadRoost();
}, 10000);
