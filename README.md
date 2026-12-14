# HootCam 2.1 — Night Studio

A local webcam studio for Windows, Linux and macOS. It shows a live picture
with face boxes and pose landmarks, applies colour effects, saves photos and
videos, and keeps the camera running while you move between pages.

HootCam has its own idea of what a camera app is: a quiet night studio. It
watches the room light, dresses the picture in named styles it calls
*plumage*, coaches how you sit in the frame, and keeps a short visual memory of
the session that it calls the *roost*.

Everything runs on the CPU with OpenCV and MediaPipe 0.10.21. There is no
PyTorch, no CUDA and no cloud service, so an Intel UHD 620 laptop is enough.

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

Open <http://127.0.0.1:5000>. Press Ctrl+C in the terminal to stop.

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

## The studio

- **Studio**: live numbers, the room light, the roost film strip with its light
  history, the three tools and the keyboard shortcuts.
- **Plumage**: seven named looks (Bare, Late Light, Newsprint, Ember, Fog,
  Noir, Signal). Each one carries tone, optics and texture together, and it
  arrives over about half a second instead of jumping. A Tailor section holds
  the individual controls: brightness, contrast, saturation, temperature,
  shadow lift, vignette, grain, blur, sharpening, monochrome and sepia. Moving
  a slider marks the look as Custom.
- **Perch**: a quiet framing coach. It follows the largest face, draws a soft
  ring and one short hint at a time, and can show third lines. The detection
  toggles live on the same page.
- **Roost**: part of the Studio page. Every five seconds HootCam keeps one
  frame and the room light; the strip holds the last 72 frames of the session
  in memory. Open a frame to see it full size, then keep it as a photo.
- **Camera**: device list, resolution, frame rate, a restart button and a
  reconnect button. The server checks every value before it restarts the
  camera. A failed camera shows the reason and a "Use test pattern" button,
  and the server retries on its own every few seconds.
- **Gallery**: photos and recordings with thumbnails, file size, date, size in
  pixels and length. A recording plays in the page. Delete asks first. "Show
  in folder" opens the file in the system file manager.
- **Settings**: media folder, idle timeout, preview fit, reduce motion and
  restore defaults.
- **About**: versions of Python, OpenCV, MediaPipe and Flask, uptime, the
  settings file path and the known limits.

The camera picture is one element that is never removed, so switching pages
does not stop or restart the stream. One capture thread serves every viewer.

### Keyboard shortcuts

| Key | Action |
| --- | --- |
| `1` to `7` | Switch page |
| `S` | Save a snapshot |
| `R` | Start or stop recording |
| `P` | Next plumage |
| `E` | Effects on or off |
| `M` | Mirror the picture |
| `C` | Coach on or off |
| `F` | Full screen preview |

## Recordings

A recording is a WebM file with VP8 video, so Edge, Chrome and Firefox play it
in the gallery. If the OpenCV build on your machine cannot encode WebM, the
recorder writes MJPG inside AVI instead; VLC plays that, a browser cannot, and
the gallery says so.

There is no audio track. OpenCV cannot capture sound, and HootCam does not ship
an audio tool.

A recording keeps the camera alive when the page is closed, and stops itself
after 30 minutes.

## Settings and files

- Settings are saved in `data/settings.json` next to the application, and are
  loaded again at the next start. A broken file is ignored, not fatal.
- Thumbnails are cached in `data/thumbs`.
- Photos and videos go to `%USERPROFILE%\Videos\HootCam` by default. Change it
  in Settings, or with `HOOTCAM_MEDIA_DIR`.
- Camera choices are saved too: source, resolution and frame rate.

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
| `HOOTCAM_CONFIDENCE` | `0.5` | Starting detection confidence |
| `HOOTCAM_MEDIA_DIR` | `Videos\HootCam` | Folder for recordings and snapshots |
| `HOOTCAM_DATA_DIR` | `data` | Folder for the settings file and thumbnail cache |
| `HOOTCAM_IDLE_TIMEOUT` | `15` | Stop the camera after this many seconds with no viewer. `0` keeps it on |
| `HOOTCAM_DEBUG` | off | Set to `1` for Flask debug mode |
| `HOOTCAM_SECRET_KEY` | `dev-only-change-me` | Flask secret key |

Example: `HOOTCAM_CAMERA=1 ./run.sh` uses the second camera.

Detection runs on a small copy (longest side 640), so a smaller capture size
mainly saves encoding time. On a slow laptop, try `HOOTCAM_RESOLUTION=960x540`
and `HOOTCAM_FPS=15`.

## Endpoints

| Path | Purpose |
| --- | --- |
| `/` | Browser page |
| `/video`, `/video_feed` | JPEG stream (MJPEG) with the overlays |
| `/status` | Camera state, detection counts, recording state, performance |
| `/api/settings` | Camera, effects, tracking, appearance, storage, performance |
| `/api/devices` | Camera indexes 0–4 and whether each gives frames |
| `POST /api/camera` | Change source, resolution or frame rate. Restarts the camera |
| `POST /api/effects` | Change one or more effect values, or `{"look": "ember"}` |
| `GET /api/looks` | The plumages and the current one |
| `GET /api/perch` | Framing state, one hint, and the face box |
| `GET /api/roost` | Session frames as metadata (no image bytes) |
| `GET /api/roost/<id>` | One roost frame (`?full=1` for the full size) |
| `POST /api/roost/<id>/keep` | Save one roost frame as a photo |
| `POST /api/tracking` | Change tracking options |
| `POST /api/preferences` | Change the media folder, idle timeout or appearance |
| `POST /api/settings/reset` | Restore the default effects, tracking and preferences |
| `POST /api/snapshot` | Save the current picture as a JPEG |
| `POST /api/recording` | `{"action": "start"}` or `{"action": "stop"}` |
| `GET /api/media` | List photos and videos in the media folder |
| `GET /api/media/<name>/thumb` | JPEG thumbnail, made on first request |
| `DELETE /api/media/<name>` | Delete one file |
| `POST /api/media/reveal` | Open a file or the media folder in the file manager |
| `GET /media/file/<name>` | The full photo or video, with range requests |
| `GET /api/health` | Versions, uptime and paths |

`POST` requests from another site are refused, and a body over 4 KB is refused.

## Performance numbers

`/status` has a `performance` object. All values are measured, except
`dropped_fps`, which is an estimate.

| Field | Meaning |
| --- | --- |
| `capture_fps` | Frames read from the camera each second |
| `detection_fps` | Frames fully processed and sent each second |
| `frame_ms` | Average time to detect, encode and queue one frame |
| `source_fps` | Frame rate the camera reports |
| `dropped_fps` | Estimate of source frames that did not reach the page |
| `late_frames` | Frames slower than the target frame rate, so the picture stutters |
| `frames` | Frames processed since the camera started |
| `cpu_percent` | CPU used by the app, as a percentage of one core |

On Windows, HootCam asks the camera for MJPG at the chosen size and keeps a
one-frame buffer, to cut latency. Not every driver obeys these settings.

## Tests

Tests need no webcam. They use a short generated video, the test pattern and
stub trackers.

```
venv/Scripts/python -m pip install -r requirements-dev.txt   (Windows)
venv/bin/python -m pip install -r requirements-dev.txt       (Linux, macOS)

venv/Scripts/python -m pytest
```

## Known limits

- Video only. A recording has no audio track.
- The roost is memory only: 72 frames, no disk writes until you keep one, and
  it starts empty at each launch.
- The perch ring is drawn by the page from the face box the server detects.
  It needs a real face to appear; the test pattern has none.
- Object detection, background replacement and gesture recognition are not
  included: they need model files that are not installed.
- Camera names come from OpenCV, so they show as Camera 0 to Camera 4.
- The camera picture is a JPEG stream. It is not a WebRTC call.
- HootCam has no sign-in. Keep it on `127.0.0.1` unless you trust everyone on
  your network.

## Project layout

```
app.py                  Entry point (keeps run.sh and run.bat working)
hootcam/
  __init__.py           App factory: config, studio, routes
  config.py             Settings from environment variables
  studio.py             Camera, effects, tracking, media and persistence
  state.py              Live settings shared with the capture thread
  settings_store.py     JSON settings file
  camera/               Source, capture thread, manager, device probe
  processing/           Effects, frame helpers, detection pipeline, metrics
  tracking/             Face, pose and face mesh trackers
  media/                Recorder and media library
  web/                  Routes, page template, page script, stylesheet
requirements.txt        Pinned CPU-only dependencies
requirements-dev.txt    pytest, only for running the tests
tests/                  Tests that need no webcam
install.sh/.bat         Setup scripts
run.sh/.bat             Start scripts
```
