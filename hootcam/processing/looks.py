"""Plumage: named visual styles for the camera.

A plumage is not a pile of sliders. It is one idea: the last of the fire, a
page of newsprint, a foggy morning. Each one carries a full set of effect
values, so choosing it changes tone, optics and texture together.

When a plumage changes, the picture glides to the new values in about half a
second instead of jumping. Moving a slider creates the "custom" state, and
that state changes at once, because the hand is already on the control.
"""

import time

from .effects import DEFAULT_EFFECTS, FLAGS, INTEGER_LIMITS

# id -> name, tagline, two swatch colours for the card, and the effect values.
LOOKS = (
    {
        "id": "bare",
        "name": "Bare",
        "tagline": "No plumage. Just you.",
        "swatch": ["#2a2620", "#151311"],
        "values": {
            "brightness": 0,
            "contrast": 0,
            "saturation": 0,
            "temperature": 0,
            "blur": 0,
            "sharpen": 0,
            "vignette": 0,
            "grain": 0,
            "lift": 0,
            "grayscale": False,
            "sepia": False,
        },
    },
    {
        "id": "late-light",
        "name": "Late Light",
        "tagline": "One lamp at midnight.",
        "swatch": ["#7a5230", "#2a1c14"],
        "values": {
            "brightness": 9,
            "contrast": -8,
            "saturation": 5,
            "temperature": 15,
            "blur": 0,
            "sharpen": 0,
            "vignette": 26,
            "grain": 5,
            "lift": 14,
            "grayscale": False,
            "sepia": False,
        },
    },
    {
        "id": "newsprint",
        "name": "Newsprint",
        "tagline": "Tomorrow's front page.",
        "swatch": ["#e8e2d4", "#6c665c"],
        "values": {
            "brightness": 6,
            "contrast": 24,
            "saturation": 0,
            "temperature": 0,
            "blur": 0,
            "sharpen": 12,
            "vignette": 16,
            "grain": 16,
            "lift": 0,
            "grayscale": True,
            "sepia": False,
        },
    },
    {
        "id": "ember",
        "name": "Ember",
        "tagline": "The last of the fire.",
        "swatch": ["#d07a3a", "#3a1408"],
        "values": {
            "brightness": 3,
            "contrast": 14,
            "saturation": 12,
            "temperature": 27,
            "blur": 0,
            "sharpen": 6,
            "vignette": 40,
            "grain": 7,
            "lift": 4,
            "grayscale": False,
            "sepia": False,
        },
    },
    {
        "id": "fog",
        "name": "Fog",
        "tagline": "Early morning, half awake.",
        "swatch": ["#8fa6a8", "#2b3436"],
        "values": {
            "brightness": 11,
            "contrast": -15,
            "saturation": -26,
            "temperature": -13,
            "blur": 1,
            "sharpen": 0,
            "vignette": 8,
            "grain": 4,
            "lift": 22,
            "grayscale": False,
            "sepia": False,
        },
    },
    {
        "id": "noir",
        "name": "Noir",
        "tagline": "One window, one light.",
        "swatch": ["#b8b2a6", "#0b0a0c"],
        "values": {
            "brightness": -4,
            "contrast": 34,
            "saturation": 0,
            "temperature": 0,
            "blur": 0,
            "sharpen": 10,
            "vignette": 54,
            "grain": 9,
            "lift": 0,
            "grayscale": True,
            "sepia": False,
        },
    },
    {
        "id": "signal",
        "name": "Signal",
        "tagline": "Clear for the call.",
        "swatch": ["#9fd8cf", "#1d2a2c"],
        "values": {
            "brightness": 4,
            "contrast": 12,
            "saturation": 14,
            "temperature": -6,
            "blur": 0,
            "sharpen": 24,
            "vignette": 6,
            "grain": 0,
            "lift": 2,
            "grayscale": False,
            "sepia": False,
        },
    },
)

LOOK_IDS = tuple(look["id"] for look in LOOKS)
DURATION = 0.45


def look_params(name):
    """Effect values for one plumage, or None for an unknown name."""
    for look in LOOKS:
        if look["id"] == name:
            values = dict(DEFAULT_EFFECTS)
            values.pop("look", None)
            values.update(look["values"])
            values["enabled"] = True
            return values
    return None


def look_payload():
    """The list the page needs: no server paths, no secrets."""
    return [
        {
            "id": look["id"],
            "name": look["name"],
            "tagline": look["tagline"],
            "swatch": list(look["swatch"]),
        }
        for look in LOOKS
    ]


class LookAnimator:
    """Blend between plumages so the picture changes like a dimmer."""

    def __init__(self, duration=DURATION, clock=time.perf_counter):
        self._duration = float(duration)
        self._clock = clock
        self._look = None
        self._current = None
        self._from = None
        self._to = None
        self._started = 0.0

    def step(self, target, now=None):
        """Return the effect values to render for this frame."""
        now = self._clock() if now is None else now
        look = str(target.get("look") or "bare")
        numbers = {key: target.get(key, 0) for key in INTEGER_LIMITS}
        flags = {key: bool(target.get(key)) for key in FLAGS}

        if self._current is None or look == "custom":
            self._look = look
            self._current = dict(numbers)
            self._flags = dict(flags)
            self._from = None
            return self._merge(numbers, flags, look)

        if look != self._look:
            self._look = look
            self._from = dict(self._current)
            self._to = dict(numbers)
            self._to_flags = dict(flags)
            self._started = now

        if self._from is not None:
            progress = (now - self._started) / self._duration
            if progress >= 1.0:
                self._current = dict(self._to)
                self._flags = dict(self._to_flags)
                self._from = None
            else:
                progress = max(0.0, progress)
                self._current = {
                    key: self._from[key] + (self._to[key] - self._from[key]) * progress
                    for key in self._from
                }
        else:
            self._current = dict(numbers)
            self._flags = dict(flags)

        return self._merge(self._current, self._flags, look)

    @staticmethod
    def _merge(numbers, flags, look):
        merged = dict(numbers)
        merged.update(flags)
        merged["look"] = look
        return merged
