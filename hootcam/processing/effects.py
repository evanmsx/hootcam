"""Lightweight colour and detail effects for the live picture.

Every effect is a plain OpenCV operation on the BGR frame. There is no GPU
code and no extra package: the same code runs on an Intel UHD 620 laptop.
The renderer rebuilds its lookup table only when the numbers change, so a
steady preview costs one table lookup per pixel.
"""

import cv2
import numpy as np

DEFAULT_EFFECTS = {
    "enabled": True,
    "look": "bare",
    "brightness": 0,
    "contrast": 0,
    "saturation": 0,
    "temperature": 0,
    "grayscale": False,
    "sepia": False,
    "blur": 0,
    "sharpen": 0,
    "vignette": 0,
    "grain": 0,
    "lift": 0,
    "mirror": False,
}

# Whole numbers only, with the accepted range.
INTEGER_LIMITS = {
    "brightness": (-100, 100),
    "contrast": (-100, 100),
    "saturation": (-100, 100),
    "temperature": (-100, 100),
    "blur": (0, 15),
    "sharpen": (0, 100),
    "vignette": (0, 100),
    "grain": (0, 100),
    "lift": (0, 100),
}

FLAGS = ("enabled", "grayscale", "sepia", "mirror")

LABELS = {
    "brightness": "Brightness",
    "contrast": "Contrast",
    "saturation": "Saturation",
    "temperature": "Temperature",
    "blur": "Blur",
    "sharpen": "Sharpening",
    "vignette": "Vignette",
    "grain": "Grain",
    "lift": "Shadow lift",
}

# Colour matrices for BGR input, in output order blue, green, red.
_SEPIA_BGR = np.array(
    [
        [0.131, 0.534, 0.272],
        [0.168, 0.686, 0.349],
        [0.189, 0.769, 0.393],
    ],
    dtype=np.float32,
)
_GRAY_BGR = np.array(
    [
        [0.114, 0.587, 0.299],
        [0.114, 0.587, 0.299],
        [0.114, 0.587, 0.299],
    ],
    dtype=np.float32,
)


def default_effects():
    return dict(DEFAULT_EFFECTS)


def validate_effects(payload):
    """Return (patch, errors) for an effects update from the page."""
    if not isinstance(payload, dict):
        return {}, ["Send a JSON object."]

    patch = {}
    errors = []

    for key, (low, high) in INTEGER_LIMITS.items():
        if key not in payload:
            continue
        value = payload[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            errors.append("{0} must be a whole number.".format(LABELS[key]))
            continue
        value = int(value)
        if not low <= value <= high:
            errors.append(
                "{0} must be from {1} to {2}.".format(LABELS[key], low, high)
            )
            continue
        patch[key] = value

    for key in FLAGS:
        if key in payload:
            if not isinstance(payload[key], bool):
                errors.append("{0} must be true or false.".format(key.capitalize()))
                continue
            patch[key] = payload[key]

    if not patch and not errors:
        errors.append("No effect settings to change.")

    return patch, errors


class EffectRenderer:
    """Apply the effect settings to a frame, with a cached colour table."""

    def __init__(self):
        self._key = None
        self._lut = None
        self._matrix = None
        self._dark = None
        self._dark_key = None
        self._grain = None
        self._grain_key = None

    @staticmethod
    def is_neutral(effects):
        """True when the settings cannot change a single pixel."""
        if not effects.get("enabled", True):
            return True
        if effects.get("mirror") or effects.get("grayscale") or effects.get("sepia"):
            return False
        return all(int(effects.get(key, 0) or 0) == 0 for key in INTEGER_LIMITS)

    def _prepare(self, effects):
        key = (
            int(effects.get("brightness", 0)),
            int(effects.get("contrast", 0)),
            int(effects.get("temperature", 0)),
            int(effects.get("lift", 0)),
            bool(effects.get("grayscale")),
            bool(effects.get("sepia")),
        )
        if key == self._key:
            return self._lut, self._matrix

        brightness, contrast, temperature, lift, grayscale, sepia = key
        factor = (100.0 + contrast) / 100.0
        # Warm means more red and less blue. Channels are B, G, R.
        offsets = (-temperature * 0.9, 0.0, temperature * 0.9)
        values = np.arange(256, dtype=np.float32)
        # Shadow lift: opens the dark end without touching the highlights.
        shadow = lift / 100.0 * 70.0 * np.power(1.0 - values / 255.0, 1.7)
        table = np.empty((256, 1, 3), np.uint8)
        for channel, offset in enumerate(offsets):
            table[:, 0, channel] = np.clip(
                (values - 128.0) * factor + 128.0 + brightness + offset + shadow,
                0,
                255,
            )

        matrix = None
        if grayscale:
            matrix = _GRAY_BGR
        elif sepia:
            matrix = _SEPIA_BGR

        self._key = key
        self._lut = table
        self._matrix = matrix
        return table, matrix

    def apply(self, frame, effects):
        """Return the frame with the effects applied. Never mutates the input."""
        if not effects.get("enabled", True):
            return frame
        if effects.get("mirror"):
            frame = cv2.flip(frame, 1)
        if self.is_neutral(effects):
            return frame

        blur = int(effects.get("blur", 0) or 0)
        if blur > 0:
            size = blur * 2 + 1
            frame = cv2.GaussianBlur(frame, (size, size), 0)

        table, matrix = self._prepare(effects)
        frame = cv2.LUT(frame, table)
        if matrix is not None:
            frame = cv2.transform(frame, matrix)

        saturation = int(effects.get("saturation", 0) or 0)
        if saturation:
            strength = 1.0 + saturation / 100.0
            gray = cv2.cvtColor(
                cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR
            )
            frame = cv2.addWeighted(frame, strength, gray, 1.0 - strength, 0)

        sharpen = int(effects.get("sharpen", 0) or 0)
        if sharpen:
            amount = sharpen / 100.0 * 1.2
            soft = cv2.GaussianBlur(frame, (0, 0), 1.2)
            frame = cv2.addWeighted(frame, 1.0 + amount, soft, -amount, 0)

        vignette = int(effects.get("vignette", 0) or 0)
        if vignette > 0:
            frame = self._apply_vignette(frame, vignette)

        grain = int(effects.get("grain", 0) or 0)
        if grain > 0:
            frame = self._apply_grain(frame, grain)

        return frame

    # -- texture -----------------------------------------------------------
    def _apply_vignette(self, frame, strength):
        """Darken the corners with a cached radial map."""
        height, width = frame.shape[:2]
        if self._dark_key != (width, height):
            xs = np.linspace(-1.0, 1.0, width, dtype=np.float32)
            ys = np.linspace(-1.0, 1.0, height, dtype=np.float32)
            radius = np.sqrt(ys[:, None] ** 2 + xs[None, :] ** 2) / 1.4142
            falloff = np.clip(radius**1.7, 0.0, 1.0) * 255.0
            dark = np.repeat(falloff[:, :, None], 3, axis=2).astype(np.uint8)
            self._dark = dark
            self._dark_key = (width, height)
        if strength >= 100:
            scaled = self._dark
        else:
            scaled = cv2.convertScaleAbs(self._dark, alpha=strength / 100.0)
        return cv2.subtract(frame, scaled)

    def _apply_grain(self, frame, amount):
        """Blend a fixed noise plate over the picture, like film grain."""
        height, width = frame.shape[:2]
        if self._grain_key != (width, height):
            rng = np.random.default_rng(7)
            plate = rng.normal(128.0, 46.0, (height, width, 3))
            self._grain = np.clip(plate, 0, 255).astype(np.uint8)
            self._grain_key = (width, height)
        alpha = min(0.22, amount / 100.0 * 0.22)
        return cv2.addWeighted(frame, 1.0 - alpha, self._grain, alpha, 0)
