"""Save the user's choices in a small JSON file.

The file sits in the data folder, never in the media folder, so a recording
clean-up cannot lose the settings. A corrupt file is ignored, not fatal.
"""

import json
import os
import tempfile
from pathlib import Path


class SettingsStore:
    def __init__(self, path):
        self.path = Path(path)

    def load(self):
        try:
            raw = self.path.read_text(encoding="utf-8")
        except OSError:
            return {}
        try:
            data = json.loads(raw)
        except ValueError:
            return {}
        return data if isinstance(data, dict) else {}

    def save(self, data):
        """Write atomically. Returns True on success."""
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            handle, temp_name = tempfile.mkstemp(
                prefix="settings-", suffix=".json", dir=str(self.path.parent)
            )
            with os.fdopen(handle, "w", encoding="utf-8") as stream:
                json.dump(data, stream, indent=2, sort_keys=True)
                stream.write("\n")
            os.replace(temp_name, self.path)
            return True
        except OSError:
            return False
