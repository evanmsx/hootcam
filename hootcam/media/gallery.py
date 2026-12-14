"""Saved photos and videos: list, thumbnails, delete, reveal.

Only plain file names inside the media folder are accepted, so a request can
never reach another folder or delete something HootCam did not save.
"""

import os
import subprocess
import sys
import threading
from datetime import datetime
from pathlib import Path

import cv2

from .recorder import Recorder

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png"}
VIDEO_SUFFIXES = {".webm", ".avi", ".mp4", ".mov", ".mkv"}
MAX_ITEMS = 500
THUMB_WIDTH = 320


def safe_name(name):
    """Return a plain file name, or None for anything that looks like a path."""
    text = str(name or "").strip()
    if not text or text.startswith("."):
        return None
    if "/" in text or "\\" in text or ".." in text or "\x00" in text:
        return None
    if Path(text).name != text:
        return None
    return text


def _iso(timestamp):
    return datetime.fromtimestamp(timestamp).isoformat(timespec="seconds")


class MediaLibrary:
    """One folder of snapshots and recordings, plus a thumbnail cache."""

    def __init__(self, folder, thumb_dir):
        self.folder = Path(folder)
        self.thumb_dir = Path(thumb_dir)
        self._lock = threading.Lock()

    # -- folder ------------------------------------------------------------
    def ensure(self):
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            return True
        except OSError:
            return False

    def set_folder(self, folder):
        """Use another folder. Returns an error text, or None when it worked."""
        text = str(folder or "").strip()
        if not text:
            return "Choose a folder path."
        path = Path(text).expanduser()
        if not path.is_absolute():
            return "Use a full folder path, for example D:\\Videos\\HootCam."
        try:
            path.mkdir(parents=True, exist_ok=True)
            probe = path / ".hootcam-write-test"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
        except OSError:
            return "HootCam cannot write to that folder."
        with self._lock:
            self.folder = path
        return None

    def path(self, name):
        """Full path for a safe name that exists, else None."""
        clean = safe_name(name)
        if clean is None:
            return None
        path = self.folder / clean
        try:
            path.resolve().relative_to(self.folder.resolve())
        except (OSError, ValueError):
            return None
        return path if path.is_file() else None

    # -- listing -----------------------------------------------------------
    def list(self):
        items = []
        if not self.folder.is_dir():
            return items
        try:
            entries = list(self.folder.iterdir())
        except OSError:
            return items

        for entry in entries:
            if not entry.is_file():
                continue
            suffix = entry.suffix.lower()
            if suffix in IMAGE_SUFFIXES:
                kind = "image"
            elif suffix in VIDEO_SUFFIXES:
                kind = "video"
            else:
                continue
            try:
                stat = entry.stat()
            except OSError:
                continue
            item = {
                "name": entry.name,
                "kind": kind,
                "bytes": stat.st_size,
                "created": _iso(stat.st_mtime),
                "url": "/media/file/{0}".format(entry.name),
            }
            if kind == "image":
                image = cv2.imread(str(entry))
                if image is not None:
                    item["width"] = int(image.shape[1])
                    item["height"] = int(image.shape[0])
            else:
                capture = cv2.VideoCapture(str(entry))
                if capture.isOpened():
                    item["width"] = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
                    item["height"] = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
                    fps = float(capture.get(cv2.CAP_PROP_FPS) or 0)
                    frames = float(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
                    if fps > 0:
                        item["duration"] = round(frames / fps, 1)
                capture.release()
            items.append(item)

        items.sort(key=lambda item: item["created"], reverse=True)
        return items[:MAX_ITEMS]

    # -- thumbnails --------------------------------------------------------
    def thumb(self, name):
        path = self.path(name)
        if path is None:
            return None
        try:
            stat = path.stat()
        except OSError:
            return None
        target = self.thumb_dir / "{0}-{1}-{2}.jpg".format(
            path.stem, int(stat.st_mtime), stat.st_size
        )
        if target.is_file():
            return target

        if path.suffix.lower() in IMAGE_SUFFIXES:
            image = cv2.imread(str(path))
        else:
            capture = cv2.VideoCapture(str(path))
            ok, image = capture.read()
            capture.release()
            if not ok:
                image = None
        if image is None:
            return None

        height, width = image.shape[:2]
        if width > THUMB_WIDTH:
            scale = THUMB_WIDTH / float(width)
            image = cv2.resize(
                image,
                (THUMB_WIDTH, max(1, int(height * scale))),
                interpolation=cv2.INTER_AREA,
            )
        try:
            self.thumb_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            return None
        if not cv2.imwrite(str(target), image, [int(cv2.IMWRITE_JPEG_QUALITY), 80]):
            return None
        return target

    # -- saving ------------------------------------------------------------
    def save_jpeg(self, image, prefix="snapshot"):
        """Save a photo and return its gallery item, or None on failure."""
        if image is None or not self.ensure():
            return None
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        base = "{0}-{1}".format(prefix, stamp)
        name = base + ".jpg"
        counter = 1
        while (self.folder / name).exists():
            counter += 1
            name = "{0}-{1}.jpg".format(base, counter)

        ok, buffer = cv2.imencode(
            ".jpg", image, [int(cv2.IMWRITE_JPEG_QUALITY), 92]
        )
        if not ok:
            return None
        path = self.folder / name
        try:
            path.write_bytes(buffer.tobytes())
            stat = path.stat()
        except OSError:
            return None
        return {
            "name": name,
            "kind": "image",
            "bytes": stat.st_size,
            "created": _iso(stat.st_mtime),
            "width": int(image.shape[1]),
            "height": int(image.shape[0]),
            "url": "/media/file/{0}".format(name),
        }

    def save_bytes(self, data, prefix="moment", suffix=".jpg", size=None):
        """Write ready-made image bytes and return the gallery item."""
        if not data or not self.ensure():
            return None
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        base = "{0}-{1}".format(prefix, stamp)
        name = base + suffix
        counter = 1
        while (self.folder / name).exists():
            counter += 1
            name = "{0}-{1}{2}".format(base, counter, suffix)
        path = self.folder / name
        try:
            path.write_bytes(data)
            stat = path.stat()
        except OSError:
            return None
        item = {
            "name": name,
            "kind": "image",
            "bytes": stat.st_size,
            "created": _iso(stat.st_mtime),
            "url": "/media/file/{0}".format(name),
        }
        if size and size[0] and size[1]:
            item["width"] = int(size[0])
            item["height"] = int(size[1])
        return item

    def recorder(self, size, fps):
        return Recorder(self.folder, size, fps)

    # -- delete and reveal -------------------------------------------------
    def delete(self, name):
        path = self.path(name)
        if path is None:
            return False
        try:
            path.unlink()
        except OSError:
            return False
        return True

    def reveal(self, name=None):
        """Open the file, or its folder, in the system file manager."""
        if name:
            path = self.path(name)
            if path is None:
                return False
        else:
            if not self.ensure():
                return False
            path = self.folder
        try:
            if sys.platform.startswith("win"):
                os.startfile(str(path))  # noqa: S606 - local desktop app
            elif sys.platform == "darwin":
                subprocess.Popen(["open", "-R", str(path)])
            else:
                subprocess.Popen(["xdg-open", str(path.parent if path.is_file() else path)])
            return True
        except (OSError, ValueError):
            return False
