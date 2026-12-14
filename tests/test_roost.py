import numpy as np

from hootcam.media.gallery import MediaLibrary
from hootcam.media.roost import RoostBuffer


def _frame(value=120):
    frame = np.full((120, 160, 3), value, np.uint8)
    frame[40:80, 60:100] = 240
    return frame


def test_the_first_frame_is_kept(tmp_path):
    roost = RoostBuffer(interval=5.0)
    assert roost.capture(_frame(), brightness=40.0, faces=1, now=0.0) is True
    assert roost.count() == 1


def test_frames_inside_the_interval_are_skipped():
    roost = RoostBuffer(interval=5.0)
    roost.capture(_frame(), now=0.0)
    assert roost.capture(_frame(), now=1.0) is False
    assert roost.capture(_frame(), now=4.9) is False
    assert roost.capture(_frame(), now=5.1) is True
    assert roost.count() == 2


def test_items_carry_time_light_and_faces_but_not_image_bytes():
    roost = RoostBuffer(interval=5.0)
    roost.capture(_frame(), brightness=31.5, faces=2, now=100.0)
    item = roost.items()[0]
    assert set(item) == {"id", "time", "brightness", "faces"}
    assert item["brightness"] == 31.5
    assert item["faces"] == 2


def test_the_buffer_is_bounded():
    roost = RoostBuffer(interval=1.0, max_items=3)
    for index in range(6):
        roost.capture(_frame(20 * index), now=float(index) * 2)
    assert roost.count() == 3
    assert [item["id"] for item in roost.items()] == [4, 5, 6]


def test_a_frame_can_be_read_as_a_thumbnail_and_as_a_full_image():
    roost = RoostBuffer(interval=1.0)
    roost.capture(_frame(), now=0.0)
    item = roost.items()[0]

    thumb = roost.get(item["id"])
    full = roost.get(item["id"], thumb=False)
    assert thumb and full
    assert len(thumb) < len(full)
    assert roost.get(999) is None


def test_keeping_a_moment_writes_a_photo(tmp_path):
    roost = RoostBuffer(interval=1.0)
    roost.capture(_frame(), now=0.0)
    item = roost.items()[0]

    library = MediaLibrary(tmp_path / "media", tmp_path / "thumbs")
    saved = roost.keep(item["id"], library)

    assert saved is not None
    assert saved["name"].startswith("moment-")
    assert (tmp_path / "media" / saved["name"]).is_file()
    assert library.list()[0]["name"] == saved["name"]


def test_keeping_an_unknown_moment_returns_none(tmp_path):
    roost = RoostBuffer(interval=1.0)
    library = MediaLibrary(tmp_path / "media", tmp_path / "thumbs")
    assert roost.keep(42, library) is None
