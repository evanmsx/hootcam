"""Configuration settings for HootCam.

All values can be changed with environment variables, so the defaults work on
a normal laptop (Intel UHD 620 or similar) without editing this file.
"""

import os

# Values tuned for CPU-only graphics: a 720p capture keeps work small, and
# detection runs on a copy whose longest side is at most 640 pixels.
RESOLUTION = (1280, 720)
DETECTION_MAX_SIDE = 640
TARGET_FPS = 24
JPEG_QUALITY = 80


class Config:
    # Flask settings
    SECRET_KEY = os.environ.get("HOOTCAM_SECRET_KEY", "dev-only-change-me")
    DEBUG = os.environ.get("HOOTCAM_DEBUG", "").lower() in ("1", "true", "yes")
    HOST = os.environ.get("HOOTCAM_HOST", "0.0.0.0")
    PORT = int(os.environ.get("HOOTCAM_PORT", "5000"))

    # Video settings
    # Camera index ("0" is the default webcam) or a video file path.
    CAMERA_SOURCE = os.environ.get("HOOTCAM_CAMERA", "0")
    RESOLUTION = RESOLUTION
    TARGET_FPS = TARGET_FPS
    JPEG_QUALITY = JPEG_QUALITY
    MAX_READ_FAILURES = 30

    # Detection settings
    DETECTION_CONFIDENCE = float(os.environ.get("HOOTCAM_CONFIDENCE", "0.5"))
    DETECTION_MAX_SIDE = DETECTION_MAX_SIDE

    # Object detection is not part of this release. The old placeholder values
    # (MODEL_PATH, BATCH_SIZE, EPOCHS, LEARNING_RATE, VIDEO_INPUT_PATH) were
    # removed because no code used them.
