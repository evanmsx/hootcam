"""HootCam - webcam streaming with visible face detection and pose landmarks.

Path A: this app uses the MediaPipe 0.10.x legacy Solutions API
(mediapipe==0.10.21), which is CPU-only and works on integrated graphics such
as Intel UHD 620.
"""

import atexit
import collections
import os
import threading
import time

import cv2
import mediapipe as mp
from flask import Flask, Response, jsonify, render_template, stream_with_context

import config

app = Flask(__name__)
app.config.from_object(config.Config)

mp_face_detection = mp.solutions.face_detection
mp_pose = mp.solutions.pose
mp_drawing = mp.solutions.drawing_utils


def _scaled_copy(frame, max_side):
    """Return a copy of the frame whose longest side is at most max_side."""
    height, width = frame.shape[:2]
    longest = max(width, height)
    if not max_side or longest <= max_side:
        return frame
    scale = max_side / float(longest)
    size = (max(1, int(width * scale)), max(1, int(height * scale)))
    return cv2.resize(frame, size, interpolation=cv2.INTER_AREA)


def process_frame(frame, face_detection, pose, max_side=640):
    """Detect faces and a pose in one frame and draw both results on it.

    Detection runs on a smaller copy for speed on low-power CPUs. MediaPipe
    returns normalized coordinates, so the drawings land correctly on the full
    size frame. Returns (annotated_frame, stats).
    """
    rgb = cv2.cvtColor(_scaled_copy(frame, max_side), cv2.COLOR_BGR2RGB)
    rgb.flags.writeable = False
    face_results = face_detection.process(rgb)
    pose_results = pose.process(rgb)
    rgb.flags.writeable = True

    face_count = 0
    if face_results.detections:
        for detection in face_results.detections:
            face_count += 1
            mp_drawing.draw_detection(frame, detection)
    if pose_results.pose_landmarks:
        mp_drawing.draw_landmarks(
            frame, pose_results.pose_landmarks, mp_pose.POSE_CONNECTIONS
        )

    return frame, {"faces": face_count, "pose": bool(pose_results.pose_landmarks)}


class CameraStream:
    """Read a video source in a background thread and share JPEG frames.

    One capture is shared by all viewers, so a second browser does not open the
    device again. The thread stops and the device is released in close().
    """

    def __init__(self, source, width, height, fps, jpeg_quality, confidence,
                 max_side, max_failures):
        self.source = source
        self.width = width
        self.height = height
        self.fps = fps
        self.jpeg_quality = jpeg_quality
        self.confidence = confidence
        self.max_side = max_side
        self.max_failures = max_failures

        self._capture = None
        self._thread = None
        self._stop = threading.Event()
        self._condition = threading.Condition()
        self._jpeg = None
        self._frame_id = 0
        self._error = None
        self._stats = {"faces": 0, "pose": False}
        self._fps = 0.0
        self._frame_times = collections.deque(maxlen=20)
        self._is_file = not str(source).isdigit()

    # -- lifecycle ---------------------------------------------------------
    def start(self):
        """Open the source and start the reader thread. False if it failed."""
        self._capture = self._open_capture()
        if self._capture is None:
            return False
        self._thread = threading.Thread(
            target=self._run, name="hootcam-camera", daemon=True
        )
        self._thread.start()
        return True

    def _open_capture(self):
        text = str(self.source)
        if text.isdigit():
            index = int(text)
            backend = None
            if os.name == "nt":
                # DirectShow starts faster and is more reliable on Windows.
                backend = cv2.CAP_DSHOW
            elif hasattr(cv2, "CAP_V4L2"):
                backend = cv2.CAP_V4L2
            candidates = [(index, backend), (index, None)] if backend else [(index, None)]
        else:
            candidates = [(text, None)]

        for source, backend in candidates:
            capture = (
                cv2.VideoCapture(source)
                if backend is None
                else cv2.VideoCapture(source, backend)
            )
            if capture.isOpened():
                if self.width and self.height:
                    capture.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
                    capture.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
                return capture
            capture.release()

        if self._is_file:
            self._set_error(
                "Cannot open the video file '{0}'. Check the path in "
                "HOOTCAM_CAMERA.".format(text)
            )
        else:
            self._set_error(
                "No camera found at source '{0}'. Connect a webcam, close other "
                "apps that use it, then reload the page. On Windows, allow "
                "camera access in Settings > Privacy > Camera.".format(text)
            )
        return None

    def _run(self):
        frame_interval = 1.0 / max(1, int(self.fps or 24))
        failures = 0
        try:
            with mp_face_detection.FaceDetection(
                model_selection=0, min_detection_confidence=self.confidence
            ) as face_detection, mp_pose.Pose(
                model_complexity=1, min_detection_confidence=self.confidence
            ) as pose:
                while not self._stop.is_set():
                    started = time.perf_counter()
                    ok, frame = self._capture.read()
                    if not ok or frame is None:
                        if self._is_file:
                            # Rewind a test or demo clip instead of stopping.
                            self._capture.set(cv2.CAP_PROP_POS_FRAMES, 0)
                            time.sleep(0.05)
                            continue
                        failures += 1
                        if failures >= self.max_failures:
                            self._set_error(
                                "The camera stopped sending frames. Check the "
                                "connection and reload the page."
                            )
                            return
                        time.sleep(0.1)
                        continue
                    failures = 0

                    frame, stats = process_frame(
                        frame, face_detection, pose, self.max_side
                    )
                    encoded, jpeg = cv2.imencode(
                        ".jpg",
                        frame,
                        [int(cv2.IMWRITE_JPEG_QUALITY), int(self.jpeg_quality)],
                    )
                    if not encoded:
                        continue

                    with self._condition:
                        self._jpeg = jpeg.tobytes()
                        self._frame_id += 1
                        self._stats = stats
                        self._frame_times.append(started)
                        if len(self._frame_times) > 1:
                            span = self._frame_times[-1] - self._frame_times[0]
                            if span > 0:
                                self._fps = round(
                                    (len(self._frame_times) - 1) / span, 1
                                )
                        self._condition.notify_all()

                    remaining = frame_interval - (time.perf_counter() - started)
                    if remaining > 0:
                        time.sleep(remaining)
        except Exception as exc:  # keep the server alive and report the reason
            self._set_error("Video processing failed: {0}".format(exc))
        finally:
            self._release()

    def close(self):
        """Stop the reader thread and release the device."""
        self._stop.set()
        with self._condition:
            self._condition.notify_all()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        self._release()

    def _release(self):
        capture, self._capture = self._capture, None
        if capture is not None:
            capture.release()

    def _set_error(self, message):
        with self._condition:
            self._error = message
            self._condition.notify_all()

    # -- state -------------------------------------------------------------
    @property
    def error(self):
        with self._condition:
            return self._error

    def status(self):
        with self._condition:
            return {
                "running": bool(
                    self._thread is not None
                    and self._thread.is_alive()
                    and not self._error
                ),
                "fps": self._fps,
                "faces": self._stats["faces"],
                "pose": self._stats["pose"],
                "error": self._error,
                "source": str(self.source),
                "resolution": [self.width, self.height],
            }

    # -- streaming ---------------------------------------------------------
    def frames(self):
        """Yield JPEG frames as an MJPEG stream body."""
        last_id = -1
        while not self._stop.is_set():
            with self._condition:
                self._condition.wait_for(
                    lambda: self._frame_id != last_id or self._error or self._stop.is_set(),
                    timeout=5.0,
                )
                if self._stop.is_set():
                    return
                if self._error:
                    return
                if self._jpeg is None or self._frame_id == last_id:
                    continue
                last_id = self._frame_id
                jpeg = self._jpeg

            header = b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n" % len(jpeg)
            yield header + jpeg + b"\r\n"


_camera = None
_camera_lock = threading.Lock()


def get_camera():
    """Return the shared camera stream, opening it on first use."""
    global _camera
    with _camera_lock:
        if _camera is None:
            width, height = app.config["RESOLUTION"]
            _camera = CameraStream(
                source=app.config["CAMERA_SOURCE"],
                width=width,
                height=height,
                fps=app.config["TARGET_FPS"],
                jpeg_quality=app.config["JPEG_QUALITY"],
                confidence=app.config["DETECTION_CONFIDENCE"],
                max_side=app.config["DETECTION_MAX_SIDE"],
                max_failures=app.config["MAX_READ_FAILURES"],
            )
            _camera.start()
        return _camera


def shutdown():
    """Release the camera when the process stops."""
    global _camera
    with _camera_lock:
        if _camera is not None:
            _camera.close()
            _camera = None


atexit.register(shutdown)


# -- routes -----------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")


def _stream_response():
    camera = get_camera()
    if camera.error:
        return Response(camera.error, status=503, mimetype="text/plain")
    return Response(
        stream_with_context(camera.frames()),
        mimetype="multipart/x-mixed-replace; boundary=frame",
    )


@app.route("/video_feed")
def video_feed():
    return _stream_response()


@app.route("/video")
def video():
    return _stream_response()


@app.route("/status")
def status():
    return jsonify(get_camera().status())


if __name__ == "__main__":
    host = os.environ.get("HOOTCAM_HOST", app.config["HOST"])
    port = int(os.environ.get("HOOTCAM_PORT", app.config["PORT"]))
    print("HootCam is running. Open http://{0}:{1} in your browser.".format(host, port))
    print("Press Ctrl+C to stop.")
    app.run(host=host, port=port, threaded=True)
