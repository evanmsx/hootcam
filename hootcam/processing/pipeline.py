"""Run the detection stages on one frame.

MediaPipe returns normalized coordinates, so detection on a smaller copy still
draws correctly on the full size frame.
"""

import cv2

from ..tracking.faces import FaceTracker
from ..tracking.pose import PoseTracker
from .frames import scaled_copy


class Pipeline:
    """Own the trackers for one camera and process frames in a fixed order.

    Use it as a context manager. Any object with the same three methods
    (__enter__, __exit__, process) can stand in for it in tests.
    """

    def __init__(self, confidence=0.5, max_side=640):
        self.confidence = confidence
        self.max_side = max_side
        self._face = None
        self._pose = None

    def __enter__(self):
        self.open()
        return self

    def __exit__(self, *exc_info):
        self.close()
        return False

    def open(self):
        if self._face is None:
            self._face = FaceTracker(self.confidence)
            self._face.open()
        if self._pose is None:
            self._pose = PoseTracker(self.confidence)
            self._pose.open()
        return self

    def close(self):
        for tracker in (self._face, self._pose):
            if tracker is not None:
                tracker.close()
        self._face = None
        self._pose = None

    def process(self, frame):
        """Detect faces and pose, draw both, and return (frame, stats)."""
        if self._face is None or self._pose is None:
            self.open()

        rgb = cv2.cvtColor(scaled_copy(frame, self.max_side), cv2.COLOR_BGR2RGB)
        rgb.flags.writeable = False
        faces = self._face.detect(rgb)
        pose = self._pose.detect(rgb)
        rgb.flags.writeable = True

        face_count = self._face.draw(frame, faces)
        self._pose.draw(frame, pose)
        return frame, {"faces": face_count, "pose": pose is not None}
