"""Drawing helpers, kept in one place so every overlay looks the same."""

import mediapipe as mp

mp_drawing = mp.solutions.drawing_utils


def draw_detections(frame, detections):
    """Draw each detection box and its key points. Returns the box count."""
    if not detections:
        return 0
    count = 0
    for detection in detections:
        count += 1
        mp_drawing.draw_detection(frame, detection)
    return count


def draw_pose(frame, landmarks, connections):
    """Draw pose landmarks. Returns True when something was drawn."""
    if landmarks is None:
        return False
    mp_drawing.draw_landmarks(frame, landmarks, connections)
    return True
