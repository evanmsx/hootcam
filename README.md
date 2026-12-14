# hootcam

Webcam streaming app. It shows face boxes and pose landmarks on a live video
stream in the browser.

Face detection and pose estimation use MediaPipe 0.10.21 with the legacy
Solutions API (Path A). All work happens on the CPU, so a laptop with Intel
UHD 620 graphics is enough. Object detection is not part of this version.

## Requirements

- Python 3.9 to 3.12. MediaPipe 0.10.21 has no package for Python 3.13 or newer.
- A webcam. A video file also works, for a demo without a camera.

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

## Configuration

Change these environment variables. The defaults work on a normal laptop.

| Variable | Default | Meaning |
| --- | --- | --- |
| `HOOTCAM_CAMERA` | `0` | Camera index, or a path to a video file |
| `HOOTCAM_PORT` | `5000` | HTTP port |
| `HOOTCAM_HOST` | `0.0.0.0` | Interface to listen on |
| `HOOTCAM_CONFIDENCE` | `0.5` | Minimum detection confidence, 0 to 1 |
| `HOOTCAM_DEBUG` | off | Set to `1` for Flask debug mode |
| `HOOTCAM_SECRET_KEY` | `dev-only-change-me` | Flask secret key |

Example: `HOOTCAM_CAMERA=1 ./run.sh` uses the second camera.

Speed and quality live in `config.py`: `RESOLUTION`, `TARGET_FPS`,
`JPEG_QUALITY`, and `DETECTION_MAX_SIDE`. On a slow laptop, lower
`RESOLUTION` to `(960, 540)` or `TARGET_FPS` to `15`.

## Endpoints

| Path | Purpose |
| --- | --- |
| `/` | Browser page |
| `/video` | JPEG stream (MJPEG) with the detection overlay |
| `/video_feed` | The same stream, kept for old links |
| `/status` | JSON: camera state, frame rate, face count, pose found, error |

## Troubleshooting

- **"No camera found"**: close other apps that use the camera (Teams, Zoom,
  OBS). On Windows, check Settings > Privacy > Camera. Try
  `HOOTCAM_CAMERA=1`. Then reload the page.
- **No picture after starting**: open <http://localhost:5000>, not the `https`
  address. Check the terminal for a printed error.
- **Slow or jumpy video**: lower `RESOLUTION` and `TARGET_FPS` in `config.py`.
  Run only one browser tab with the stream.
- **Linux server with no display**: OpenCV needs two system libraries. Run
  `sudo apt install libgl1 libglib2.0-0`. A normal desktop does not need this.
- **Install fails on Python 3.13**: use Python 3.12.

## Project layout

```
app.py              Flask app, camera thread, detection, drawing
config.py           Settings (environment variables + defaults)
requirements.txt    Pinned CPU-only dependencies
templates/          Browser page
static/app.js       Page script: status, reload, Picture-in-Picture
install.sh/.bat     Setup scripts
run.sh/.bat         Start scripts
```
