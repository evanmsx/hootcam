"""The live studio: camera, settings, effects, tracking and saved media."""

from pathlib import Path

from .camera.manager import CameraManager
from .camera.settings import validate_camera_update
from .media.gallery import MediaLibrary
from .media.roost import RoostBuffer
from .processing.effects import FLAGS, INTEGER_LIMITS, default_effects, validate_effects
from .processing.looks import LOOK_IDS, look_params, look_payload
from .settings_store import SettingsStore
from .state import LiveState
from .tracking.settings import default_tracking, validate_tracking

VERSION = "2.1"
DEFAULT_APPEARANCE = {"preview_fit": "contain", "reduce_motion": False}
PREVIEW_FITS = ("contain", "cover")
DEFAULT_IDLE_TIMEOUT = 15
MIN_IDLE_TIMEOUT = 0
MAX_IDLE_TIMEOUT = 300


class Studio:
    """Hold the parts of the app that outlive one request.

    The manager owns the camera. The live states carry the effect, tracking and
    appearance choices to the capture thread. Everything the user changes is
    written to the settings file, so it survives a restart.
    """

    def __init__(self, config, persist=True):
        self._config = dict(config)
        self._persist = bool(persist)
        self.store = SettingsStore(config["SETTINGS_PATH"])
        saved = self.store.load() if self._persist else {}

        data_dir = Path(config["DATA_DIR"])
        media_dir = Path(
            config.get("MEDIA_DIR") or (Path.home() / "Videos" / "HootCam")
        )
        self.media = MediaLibrary(media_dir, data_dir / "thumbs")
        self.roost = RoostBuffer()

        camera = {
            "CAMERA_SOURCE": str(config.get("CAMERA_SOURCE", "0")),
            "RESOLUTION": tuple(config.get("RESOLUTION", (1280, 720))),
            "TARGET_FPS": int(config.get("TARGET_FPS", 24)),
        }
        saved_camera = saved.get("camera")
        if isinstance(saved_camera, dict) and saved_camera:
            changes, errors = validate_camera_update(saved_camera)
            if not errors:
                if "source" in changes:
                    camera["CAMERA_SOURCE"] = changes["source"]
                if "resolution" in changes:
                    camera["RESOLUTION"] = changes["resolution"]
                if "fps" in changes:
                    camera["TARGET_FPS"] = changes["fps"]

        storage = saved.get("storage") or {}
        if isinstance(storage, dict) and isinstance(storage.get("media_dir"), str):
            self.media.set_folder(storage["media_dir"])
        self.media.ensure()

        effects = default_effects()
        saved_effects = saved.get("effects")
        if isinstance(saved_effects, dict):
            patch, errors = validate_effects(saved_effects)
            if not errors:
                effects.update(patch)
            if saved_effects.get("look") in LOOK_IDS:
                effects["look"] = saved_effects["look"]
            elif saved_effects.get("look") == "custom":
                effects["look"] = "custom"
        self.effects = LiveState(effects)

        tracking = default_tracking()
        saved_tracking = saved.get("tracking")
        if isinstance(saved_tracking, dict):
            patch, errors = validate_tracking(saved_tracking)
            if not errors:
                tracking.update(patch)
        self.tracking = LiveState(tracking)

        appearance = dict(DEFAULT_APPEARANCE)
        saved_appearance = saved.get("appearance")
        if isinstance(saved_appearance, dict):
            if saved_appearance.get("preview_fit") in PREVIEW_FITS:
                appearance["preview_fit"] = saved_appearance["preview_fit"]
            if isinstance(saved_appearance.get("reduce_motion"), bool):
                appearance["reduce_motion"] = saved_appearance["reduce_motion"]
        self.appearance = LiveState(appearance)

        idle_timeout = float(config.get("IDLE_TIMEOUT", DEFAULT_IDLE_TIMEOUT) or 0)
        saved_performance = saved.get("performance")
        if isinstance(saved_performance, dict):
            value = saved_performance.get("idle_timeout")
            if isinstance(value, int) and MIN_IDLE_TIMEOUT <= value <= MAX_IDLE_TIMEOUT:
                idle_timeout = float(value)

        self.manager = CameraManager(
            {
                **self._config,
                **camera,
                "IDLE_TIMEOUT": idle_timeout,
                "MEDIA_DIR": str(self.media.folder),
            },
            effects=self.effects,
            tracking=self.tracking,
            media=self.media,
            roost=self.roost,
        )

    # -- reads -------------------------------------------------------------
    @property
    def media_dir(self):
        return self.media.folder

    @property
    def persist_settings(self):
        return self._persist

    def preferences(self):
        return {
            "appearance": dict(self.appearance.data),
            "performance": {
                "idle_timeout": int(self.manager.idle_timeout),
                "detection_max_side": int(
                    self._config.get("DETECTION_MAX_SIDE", 640)
                ),
            },
            "storage": {"media_dir": str(self.media.folder)},
        }

    def settings_payload(self):
        payload = self.manager.settings()
        payload.update(
            {
                "version": VERSION,
                **self.preferences(),
                "effects": dict(self.effects.data),
                "tracking": dict(self.tracking.data),
                "looks": look_payload(),
            }
        )
        return payload

    # -- writes ------------------------------------------------------------
    def update_camera(self, changes):
        camera = self.manager.apply(changes)
        self.persist()
        return camera

    def update_effects(self, payload):
        """A plumage name or a numeric patch. Both are validated here."""
        if isinstance(payload, dict) and "look" in payload:
            name = str(payload.get("look") or "").strip()
            values = look_params(name)
            if values is None:
                return dict(self.effects.data), ["Unknown plumage."]
            state = self.effects.update({**values, "look": name})
            self.persist()
            return state, []

        patch, errors = validate_effects(payload)
        if errors:
            return dict(self.effects.data), errors
        if any(key in patch for key in list(INTEGER_LIMITS) + list(FLAGS)):
            # A hand on a slider is a deliberate one-off, not a plumage.
            patch["look"] = "custom"
        state = self.effects.update(patch)
        self.persist()
        return state, []

    def update_tracking(self, payload):
        patch, errors = validate_tracking(payload)
        if errors:
            return dict(self.tracking.data), errors
        state = self.tracking.update(patch)
        self.persist()
        return state, []

    def update_preferences(self, payload):
        if not isinstance(payload, dict):
            return self.preferences(), ["Send a JSON object."]

        errors = []
        appearance = payload.get("appearance") or {}
        performance = payload.get("performance") or {}
        storage = payload.get("storage") or {}

        if not isinstance(appearance, dict) or not isinstance(performance, dict):
            return self.preferences(), ["Send the settings as an object."]
        if not isinstance(storage, dict):
            return self.preferences(), ["Send the settings as an object."]

        appearance_patch = {}
        if "preview_fit" in appearance:
            if appearance["preview_fit"] in PREVIEW_FITS:
                appearance_patch["preview_fit"] = appearance["preview_fit"]
            else:
                errors.append("Preview fit must be contain or cover.")
        if "reduce_motion" in appearance:
            if isinstance(appearance["reduce_motion"], bool):
                appearance_patch["reduce_motion"] = appearance["reduce_motion"]
            else:
                errors.append("Reduce motion must be true or false.")

        idle = None
        if "idle_timeout" in performance:
            try:
                idle = int(performance["idle_timeout"])
            except (TypeError, ValueError):
                idle = None
            if idle is None or not MIN_IDLE_TIMEOUT <= idle <= MAX_IDLE_TIMEOUT:
                errors.append(
                    "Idle timeout must be a whole number from {0} to {1} seconds.".format(
                        MIN_IDLE_TIMEOUT, MAX_IDLE_TIMEOUT
                    )
                )

        if "media_dir" in storage:
            problem = self.media.set_folder(storage["media_dir"])
            if problem:
                errors.append(problem)
            else:
                self.manager.set_media_dir(self.media.folder)

        if errors:
            return self.preferences(), errors

        if appearance_patch:
            self.appearance.update(appearance_patch)
        if idle is not None:
            self.manager.set_idle_timeout(idle)
        self.persist()
        return self.preferences(), []

    def restore_defaults(self):
        self.effects.replace(default_effects())
        self.tracking.replace(default_tracking())
        self.appearance.replace(dict(DEFAULT_APPEARANCE))
        self.manager.set_idle_timeout(DEFAULT_IDLE_TIMEOUT)
        self.persist()

    def persist(self):
        if not self._persist:
            return False
        camera = self.manager.settings()
        return self.store.save(
            {
                "version": VERSION,
                "camera": {
                    "source": camera["source"],
                    "resolution": list(camera["resolution"]),
                    "fps": camera["fps"],
                },
                "effects": dict(self.effects.data),
                "tracking": dict(self.tracking.data),
                "appearance": dict(self.appearance.data),
                "performance": {"idle_timeout": int(self.manager.idle_timeout)},
                "storage": {"media_dir": str(self.media.folder)},
            }
        )

    # -- media -------------------------------------------------------------
    def snapshot(self):
        return self.manager.snapshot()

    def start_recording(self):
        return self.manager.start_recording()

    def stop_recording(self):
        return self.manager.stop_recording()

    def media_items(self):
        return self.media.list()

    def roost_items(self):
        return self.roost.items()

    def close(self):
        self.manager.close()
