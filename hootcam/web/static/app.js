// HootCam browser controls: live status, stream reload, Picture-in-Picture.

const stream = document.getElementById('stream');
const notice = document.getElementById('notice');
const pipButton = document.getElementById('pip');
const reloadButton = document.getElementById('reload');
const pipVideo = document.getElementById('pip-video');

const statCamera = document.getElementById('stat-camera');
const statFps = document.getElementById('stat-fps');
const statFaces = document.getElementById('stat-faces');
const statPose = document.getElementById('stat-pose');

let pipTimer = null;

function showNotice(message) {
  notice.textContent = message;
  notice.hidden = message === '';
}

async function fetchDataFromAPI(endpoint) {
  const response = await fetch(endpoint, { cache: 'no-store' });
  if (!response.ok) {
    throw new Error(`Request failed: ${response.status}`);
  }
  return response.json();
}

function setText(element, value) {
  if (element.textContent !== value) {
    element.textContent = value;
  }
}

async function refreshStatus() {
  try {
    const data = await fetchDataFromAPI('/status');
    setText(statCamera, data.running ? 'live' : 'stopped');
    setText(statFps, data.fps ? `${data.fps.toFixed(1)} fps` : '--');
    setText(statFaces, String(data.faces ?? 0));
    setText(statPose, data.pose ? 'detected' : 'none');
    showNotice(data.error || '');
  } catch (error) {
    setText(statCamera, 'offline');
    showNotice('Cannot reach the HootCam server. Is it running?');
  }
}

function reloadStream() {
  stream.src = `/video?t=${Date.now()}`;
}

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
    showNotice('This browser does not support Picture-in-Picture.');
    return;
  }

  if (!stream.naturalWidth) {
    showNotice('Wait for the camera stream, then try Picture-in-Picture again.');
    return;
  }

  // An <img> cannot enter Picture-in-Picture, so copy it into a canvas and
  // play that canvas as a video stream.
  const canvas = document.createElement('canvas');
  const context = canvas.getContext('2d');
  canvas.width = stream.naturalWidth;
  canvas.height = stream.naturalHeight;
  pipTimer = setInterval(() => {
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
pipButton.addEventListener('click', togglePictureInPicture);
reloadButton.addEventListener('click', reloadStream);

showNotice('');
refreshStatus();
setInterval(refreshStatus, 1000);
