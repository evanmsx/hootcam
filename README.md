# hootcam

Webcam streaming app. It shows face boxes and pose landmarks on a live video
stream in the browser.

Face detection and pose estimation use MediaPipe 0.10.21 with the legacy
Solutions API (Path A). All work happens on the CPU, so a laptop with Intel
UHD 620 graphics is enough. Object detection is not part of this version.

## Requirements

- Python 3.9 to 3.12. MediaPipe 0.10.21 has no package for Python 3.13 or newer.
- A webcam. A video file or the built-in test pattern also works, so you can
  try the app without a camera.

## Install

Windows:

```
install.bat
```

Linux or macOS:

```
./install.sh
```

Both scripts create a `venv` folder and install the pinned packages from
`requirements.txt`. If `./install.sh` is not executable, run
`chmod +x install.sh run.sh` first.

## Run

Windows:

```
run.bat
```

Linux or macOS:

```
./run.sh
```

Open <http://localhost:5000>. Press Ctrl+C in the terminal to stop.

The server listens on `127.0.0.1` only. Other computers cannot open it.

## Test mode (no webcam)

Use the built-in test pattern. It draws a moving shape and a frame counter.

```
HOOTCAM_CAMERA=synthetic ./run.sh
```

On Windows:

```
set HOOTCAM_CAMERA=synthetic
run.bat
```

A video file works too: `HOOTCAM_CAMERA=C:\videos\clip.mp4 ./run.sh`. The clip
repeats when it ends.

## Tests

Tests need no webcam. They use a short generated video and a test pattern.

```
venv/Scripts/python -m pip install -r requirements-dev.txt   (Windows)
venv/bin/python -m pip install -r requirements-dev.txt       (Linux, macOS)

venv/Scripts/python -m pytest
```

## Configuration

Change these environment variables. The defaults work on a normal laptop.

| Variable | Default | Meaning |
| --- | --- | --- |
| `HOOTCAM_CAMERA` | `0` | Camera index, a video file path, or `synthetic` |
| `HOOTCAM_PORT` | `5000` | HTTP port |
| `HOOTCAM_HOST` | `127.0.0.1` | Interface to listen on. Only change it if you want LAN access |
| `HOOTCAM_RESOLUTION` | `1280x720` | Capture size |
| `HOOTCAM_FPS` | `24` | Target frame rate |
| `HOOTCAM_JPEG_QUALITY` | `80` | Stream image quality, 1 to 100 |
| `HOOTCAM_CONFIDENCE` | `0.5` | Minimum detection confidence, 0 to 1 |
| `HOOTCAM_MEDIA_DIR` | `Videos\HootCam` | Folder for recordings and snapshots |
| `HOOTCAM_IDLE_TIMEOUT` | `15` | Stop the camera after this many seconds with no viewer. `0` keeps it on |
| `HOOTCAM_DEBUG` | off | Set to `1` for Flask debug mode |
| `HOOTCAM_SECRET_KEY` | `dev-only-change-me` | Flask secret key |

Example: `HOOTCAM_CAMERA=1 ./run.sh` uses the second camera.

Detection always runs on a small copy (longest side 640), so a smaller
capture size mainly saves encoding time. On a slow laptop, try
`HOOTCAM_RESOLUTION=960x540` and `HOOTCAM_FPS=15`.

## Endpoints

| Path | Purpose |
| --- | --- |
| `/` | Browser page |
| `/video` | JPEG stream (MJPEG) with the detection overlay |
| `/video_feed` | The same stream, kept for old links |
| `/status` | JSON: camera state, face count, pose found, error, performance |
| `/api/settings` | Current camera settings and the allowed values |
| `/api/devices` | Camera indexes 0–4 and whether each gives frames |
| `POST /api/camera` | Change source, resolution or frame rate. The camera restarts |

## Studio interface

The page has a left navigation, a live preview in the middle and a properties
panel on the right.

- **Home**: live numbers and the stream buttons.
- **Camera**: device list, resolution, frame rate, and an apply button. The
  server checks every value before it restarts the camera. A camera that gives
  no frames shows a clear message and a “Use test pattern” button.
- **Settings**: read-only server facts.
- **Effects, Tracking, AI, Gallery**: marked “Not built yet”. They hold no
  working controls.

The layout fits a 1366×768 laptop. Below 1180 px wide the properties panel
moves under the preview. Below 820 px the navigation becomes a top bar.

## Performance numbers

`/status` has a `performance` object. All values are measured, except
`dropped_fps`, which is an estimate.

| Field | Meaning |
| --- | --- |
| `capture_fps` | Frames read from the camera each second |
| `detection_fps` | Frames fully processed and sent each second |
| `frame_ms` | Average time to detect and encode one frame |
| `source_fps` | Frame rate the camera reports |
| `dropped_fps` | Estimate of source frames that did not reach the page |
| `late_frames` | Frames slower than the target frame rate, so the picture stutters |
| `frames` | Frames processed since the camera started |
| `cpu_percent` | CPU used by the app, as a percentage of one core |

On Windows, HootCam asks the camera for MJPG at the chosen size and keeps a
one-frame buffer, to cut latency. Not every driver obeys these settings.

## Troubleshooting

- **"No camera found"**: close other apps that use the camera (Teams, Zoom,
  OBS). On Windows, check Settings > Privacy > Camera. Try
  `HOOTCAM_CAMERA=1`. Then reload the page.
- **No picture after starting**: open <http://localhost:5000>, not the `https`
  address. Check the terminal for a printed error.
- **Slow or jumpy video**: open `/status` and read `frame_ms`, `late_frames`
  and `cpu_percent`. Then try `HOOTCAM_RESOLUTION=960x540` and
  `HOOTCAM_FPS=15`. Run only one browser tab with the stream.
- **Linux server with no display**: OpenCV needs two system libraries. Run
  `sudo apt install libgl1 libglib2.0-0`. A normal desktop does not need this.
- **Install fails on Python 3.13**: use Python 3.12.

## Project layout

```
app.py                  Entry point (keeps run.sh and run.bat working)
hootcam/
  __init__.py           App factory: config, camera manager, routes
  config.py             Settings (environment variables + defaults)
  camera/               Opening a source, the capture thread, the manager
  processing/           Frame helpers and the detection pipeline
  tracking/             Face and pose trackers, drawing helpers
  web/                  Routes, page template, page script
    templates/          Browser page
    static/             Page script
requirements.txt        Pinned CPU-only dependencies
requirements-dev.txt    pytest, only for running the tests
tests/                  Tests that need no webcam
install.sh/.bat         Setup scripts
run.sh/.bat             Start scripts
```
