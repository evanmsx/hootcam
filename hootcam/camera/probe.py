"""Find the camera indexes that can give frames.

Some laptops report a device that never returns a frame, so a device counts as
available only after one successful read. The index that the live camera holds
is marked active without opening it again, because a second open can disturb
the running stream.
"""

import cv2

from .settings import MAX_CAMERA_INDEX


def list_cameras(max_index=MAX_CAMERA_INDEX, opener=None, skip=None):
    """Return [{"index": i, "available": bool}] for indexes 0..max_index."""
    opener = opener or cv2.VideoCapture
    devices = []
    for index in range(int(max_index) + 1):
        if skip is not None and index == int(skip):
            devices.append({"index": index, "available": True, "active": True})
            continue
        capture = None
        available = False
        try:
            capture = opener(index)
            if capture is not None and capture.isOpened():
                ok, frame = capture.read()
                available = bool(ok and frame is not None)
        except Exception:
            available = False
        finally:
            if capture is not None:
                try:
                    capture.release()
                except Exception:
                    pass
        devices.append({"index": index, "available": available})
    return devices
