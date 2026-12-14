"""Run the detection stages on one frame.

MediaPipe returns normalized coordinates, so detection on a smaller copy still
draws correctly on the full size frame.

Tracking settings live in a :class:`~hootcam.state.LiveState`, so a toggle on
the page takes effect on the next frame without restarting the camera.
"""

import cv2

from ..state import LiveState
from ..tracking.faces import FaceTracker
from ..tracking.landmarks import FaceLandmarkTracker
from ..tracking.pose import PoseTracker
from ..tracking.settings import DEFAULT_TRACKING
from .frames import scaled_copy


class Pipeline:
    """Own the trackers for one camera and process frames in a fixed order.

    Use it as a context manager. Any object with the same methods
    (__enter__, __exit__, process) can stand in for it in tests.
    """

    def __init__(self, confidence=0.5, max_side=640, live=None):
        self.confidence = float(confidence)
        self.max_side = max_side
        self.live = live if live is not None else LiveState(DEFAULT_TRACKING)
        self._face = None
        self._pose = None
        self._landmarks = None
        self._key = None

    # -- lifecycle ---------------------------------------------------------
    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        self.close()
        return False

    def open(self):
        self._configure(self._settings())
        return self

    def close(self):
        for tracker in (self._face, self._pose, self._landmarks):
            if tracker is not None:
                tracker.close()
        self._face = None
        self._pose = None
        self._landmarks = None
        self._key = None

    # -- settings ----------------------------------------------------------
    def _settings(self):
        settings = dict(DEFAULT_TRACKING)
        settings["confidence"] = self.confidence
        data = self.live.data
        if data:
            settings.update(data)
        return settings

    def _configure(self, settings):
        key = (
            bool(settings.get("enabled", True)),
            bool(settings.get("faces", True)),
            bool(settings.get("pose", True)),
            bool(settings.get("landmarks", False)),
            round(float(settings.get("confidence", self.confidence)), 2),
            int(settings.get("model_complexity", 1)),
        )
        if key == self._key:
            return
        self._key = key

        enabled, faces, pose, landmarks, confidence, complexity = key
        self.close()
        self._key = key
        if not enabled:
            return
        if faces:
            self._face = FaceTracker(confidence)
            self._face.open()
        if pose:
            self._pose = PoseTracker(
                confidence, model_complexity=max(0, min(1, complexity))
            )
            self._pose.open()
        if landmarks:
            self._landmarks = FaceLandmarkTracker(confidence)
            self._landmarks.open()

    # -- frames ------------------------------------------------------------
    def process(self, frame):
        """Detect what is switched on, draw it, and return (frame, stats)."""
        settings = self._settings()
        self._configure(settings)

        stats = {
            "faces": 0,
            "pose": False,
            "landmarks": False,
            "tracking": bool(settings.get("enabled", True)),
            "face_boxes": [],
        }
        if not stats["tracking"]:
            return frame, stats

        rgb = cv2.cvtColor(scaled_copy(frame, self.max_side), cv2.COLOR_BGR2RGB)
        rgb.flags.writeable = False

        if self._face is not None:
            detections = self._face.detect(rgb)
            stats["faces"] = self._face.draw(frame, detections)
            stats["face_boxes"] = _face_boxes(detections)

        if self._pose is not None:
            pose = self._pose.detect(rgb)
            self._pose.draw(frame, pose)
            stats["pose"] = pose is not None

        if self._landmarks is not None:
            faces = self._landmarks.detect(rgb)
            stats["landmarks"] = self._landmarks.draw(frame, faces) > 0

        rgb.flags.writeable = True
        return frame, stats


def _face_boxes(detections, limit=3):
    """Normalized boxes for the biggest faces, so Perch can draw them."""
    boxes = []
    for detection in detections or []:
        try:
            box = detection.location_data.relative_bounding_box
        except AttributeError:
            continue
        boxes.append(
            [
                max(0.0, min(1.0, float(box.xmin))),
                max(0.0, min(1.0, float(box.ymin))),
                max(0.0, min(1.0, float(box.width))),
                max(0.0, min(1.0, float(box.height))),
            ]
        )
    boxes.sort(key=lambda item: item[2] * item[3], reverse=True)
    return boxes[:limit]
