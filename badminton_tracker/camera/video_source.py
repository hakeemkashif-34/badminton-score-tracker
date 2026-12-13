"""Live camera or recorded video file, behind one small interface.

On a Mac, the iPhone shows up through Continuity Camera as a normal
webcam. OpenCV can only number cameras (0, 1, 2...), not name them, so
find_cameras returns a snapshot from each one to pick from.
"""

import sys
import time

import cv2

# Tried in order; the first one the camera really gives is kept.
CAMERA_RESOLUTIONS = [(3840, 2160), (1920, 1080)]
DEFAULT_FPS = 30.0


def _camera_backend():
    return cv2.CAP_AVFOUNDATION if sys.platform == "darwin" else cv2.CAP_ANY


def find_cameras(max_index=6, indices=None):
    """[(index, snapshot frame)] for every camera that gives a picture.

    indices limits the search to those camera numbers."""
    found = []
    for index in (range(max_index) if indices is None else indices):
        capture = cv2.VideoCapture(index, _camera_backend())
        if capture.isOpened():
            frame = None
            # The first frames can be black while the camera wakes up.
            for _ in range(10):
                ok, frame = capture.read()
                if not ok:
                    frame = None
                    break
            if frame is not None:
                found.append((index, frame))
        capture.release()
    return found


def _request_resolution(capture):
    """Ask for the highest resolution in the list that the camera accepts."""
    for width, height in CAMERA_RESOLUTIONS:
        capture.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        capture.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        ok, frame = capture.read()
        if ok and frame.shape[1] == width and frame.shape[0] == height:
            return


class VideoSource:
    """Gives frames one at a time. A video file starts over at the end,
    unless loop is False."""

    def __init__(self, capture, name, is_file, loop=True):
        self.capture = capture
        self.name = name
        self.is_file = is_file
        self.loop = loop
        self.frame_size = None
        self.fps = capture.get(cv2.CAP_PROP_FPS) or DEFAULT_FPS
        if not 1 <= self.fps <= 240:
            self.fps = DEFAULT_FPS
        self._last_frame_time = None

    @classmethod
    def from_camera(cls, index):
        capture = cv2.VideoCapture(index, _camera_backend())
        if not capture.isOpened():
            raise RuntimeError(
                f"Can't open camera {index}. On a Mac, check that your terminal "
                "has Camera access in System Settings, Privacy and Security."
            )
        _request_resolution(capture)
        source = cls(capture, f"camera {index}", is_file=False)
        source.camera_number = index
        return source._start()

    @classmethod
    def from_file(cls, path, loop=True):
        capture = cv2.VideoCapture(str(path))
        if not capture.isOpened():
            raise RuntimeError(f"Can't open video file: {path}")
        return cls(capture, str(path), is_file=True, loop=loop)._start()

    def _start(self):
        frame = self.read()
        if frame is None:
            raise RuntimeError(f"No picture from {self.name}")
        self.first_frame = frame
        return self

    def read(self, wait=True):
        """The next frame, or None if the camera stopped giving pictures.

        A video file is played at its own speed rather than as fast as
        possible (unless wait is False, when the caller keeps the time),
        and starts over when it reaches the end if loop is True, or gives
        None if it is False.
        """
        if self.is_file and wait:
            self._wait_for_next_file_frame()
        ok, frame = self.capture.read()
        if not ok and self.is_file and self.loop:
            self.rewind()
            ok, frame = self.capture.read()
        if not ok:
            return None
        self.frame_size = (frame.shape[1], frame.shape[0])
        return frame

    def rewind(self):
        """Back to the start of a video file."""
        self.capture.set(cv2.CAP_PROP_POS_FRAMES, 0)

    def _wait_for_next_file_frame(self):
        now = time.monotonic()
        if self._last_frame_time is not None:
            delay = 1.0 / self.fps - (now - self._last_frame_time)
            if delay > 0:
                time.sleep(delay)
        self._last_frame_time = time.monotonic()

    def release(self):
        self.capture.release()
