"""Face landmarks with the MediaPipe Face Mesh model.

The model files ship inside the mediapipe wheel, so this needs no download
and no extra package. It is heavier than the face box, so it is off by
default and can be switched on from the Tracking page.
"""

import mediapipe as mp

mp_face_mesh = mp.solutions.face_mesh
mp_drawing = mp.solutions.drawing_utils

DOT = mp_drawing.DrawingSpec(color=(246, 92, 139), thickness=1, circle_radius=1)


class FaceLandmarkTracker:
    """Find up to two faces and draw their landmark points."""

    def __init__(self, confidence=0.5, max_faces=2):
        self.confidence = confidence
        self.max_faces = max_faces
        self._mesh = None

    def open(self):
        if self._mesh is None:
            self._mesh = mp_face_mesh.FaceMesh(
                max_num_faces=self.max_faces,
                refine_landmarks=False,
                min_detection_confidence=self.confidence,
                min_tracking_confidence=0.5,
            )
        return self

    def close(self):
        mesh, self._mesh = self._mesh, None
        if mesh is not None:
            mesh.close()

    def detect(self, rgb):
        if self._mesh is None:
            self.open()
        result = self._mesh.process(rgb)
        return result.multi_face_landmarks

    def draw(self, frame, faces):
        if not faces:
            return 0
        for face in faces:
            mp_drawing.draw_landmarks(
                frame, face, None, landmark_drawing_spec=DOT
            )
        return len(faces)
