from hootcam.camera.probe import list_cameras


class FakeCapture:
    def __init__(self, opened, gives_frame=True):
        self._opened = opened
        self._gives_frame = gives_frame
        self.released = False

    def isOpened(self):
        return self._opened

    def read(self):
        if not self._gives_frame:
            return False, None
        return True, object()

    def release(self):
        self.released = True


def test_probe_marks_only_working_cameras():
    def opener(index):
        return FakeCapture(opened=(index == 1))

    devices = list_cameras(max_index=3, opener=opener)

    assert [device["index"] for device in devices] == [0, 1, 2, 3]
    assert [device["available"] for device in devices] == [False, True, False, False]


def test_probe_rejects_a_device_that_gives_no_frame():
    def opener(index):
        return FakeCapture(opened=True, gives_frame=False)

    devices = list_cameras(max_index=1, opener=opener)

    assert [device["available"] for device in devices] == [False, False]


def test_probe_marks_the_active_index_without_opening_it():
    opened = []

    class Capture:
        def isOpened(self):
            return True

        def read(self):
            return True, object()

        def release(self):
            pass

    def opener(index):
        opened.append(index)
        return Capture()

    devices = list_cameras(max_index=1, opener=opener, skip=0)

    assert opened == [1]
    assert devices[0] == {"index": 0, "available": True, "active": True}
    assert devices[1]["available"] is True


def test_probe_survives_a_driver_error():
    def opener(index):
        raise RuntimeError("driver error")

    devices = list_cameras(max_index=1, opener=opener)

    assert [device["available"] for device in devices] == [False, False]
