"""Pose landmarks with the MediaPipe Solutions API (mediapipe 0.10.21)."""

import mediapipe as mp

from .draw import draw_pose

mp_pose = mp.solutions.pose


class PoseTracker:
    """Detect one body pose in an RGB frame and draw it on the BGR frame."""

    def __init__(self, confidence=0.5, model_complexity=1):
        self.confidence = confidence
        self.model_complexity = model_complexity
        self._pose = None

    def open(self):
        if self._pose is None:
            self._pose = mp_pose.Pose(
                model_complexity=self.model_complexity,
                min_detection_confidence=self.confidence,
            )
        return self

    def close(self):
        pose, self._pose = self._pose, None
        if pose is not None:
            pose.close()

    def detect(self, rgb):
        if self._pose is None:
            self.open()
        return self._pose.process(rgb).pose_landmarks

    def draw(self, frame, landmarks):
        return draw_pose(frame, landmarks, mp_pose.POSE_CONNECTIONS)
