"""Face detection with the MediaPipe Solutions API (mediapipe 0.10.21)."""

import mediapipe as mp

from .draw import draw_detections

mp_face_detection = mp.solutions.face_detection


class FaceTracker:
    """Detect faces in an RGB frame and draw the results on the BGR frame."""

    def __init__(self, confidence=0.5, model_selection=0):
        self.confidence = confidence
        self.model_selection = model_selection
        self._detector = None

    def open(self):
        if self._detector is None:
            self._detector = mp_face_detection.FaceDetection(
                model_selection=self.model_selection,
                min_detection_confidence=self.confidence,
            )
        return self

    def close(self):
        detector, self._detector = self._detector, None
        if detector is not None:
            detector.close()

    def detect(self, rgb):
        if self._detector is None:
            self.open()
        return self._detector.process(rgb).detections

    def draw(self, frame, detections):
        return draw_detections(frame, detections)
