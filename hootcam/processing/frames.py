"""Frame helpers shared by the processing stages."""

import cv2


def scaled_copy(frame, max_side):
    """Return a copy of the frame whose longest side is at most max_side.

    Detection runs on this small copy for speed on low-power CPUs such as the
    Intel UHD 620 laptops HootCam targets.
    """
    height, width = frame.shape[:2]
    longest = max(width, height)
    if not max_side or longest <= max_side:
        return frame
    scale = max_side / float(longest)
    size = (max(1, int(width * scale)), max(1, int(height * scale)))
    return cv2.resize(frame, size, interpolation=cv2.INTER_AREA)
