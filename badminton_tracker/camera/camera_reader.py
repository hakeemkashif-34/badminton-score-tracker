"""Reads a live camera on its own thread, so frames keep coming in (and
go into the frame history) while the detector is busy with an older one.
Only the camera is read here; all windows stay on the main thread."""

import threading
import time

from badminton_tracker.referee.frame_history import FrameHistory


class CameraReader:
    def __init__(self, source):
        self.source = source
        self.history = FrameHistory()
        self.lock = threading.Lock()
        self.latest = None  # (time, frame) not yet taken
        self.stopped = False  # the camera stopped giving pictures
        self.running = True
        self.thread = threading.Thread(target=self._read_frames, daemon=True)
        self.thread.start()

    def _read_frames(self):
        while self.running:
            frame = self.source.read(wait=False)
            if frame is None:
                self.stopped = True
                return
            now = time.monotonic()
            with self.lock:
                self.history.add(now, frame)
                self.latest = (now, frame)

    def take_latest(self):
        """The newest (time, frame) since the last call, or None."""
        with self.lock:
            latest, self.latest = self.latest, None
        return latest

    def frames_before(self, time):
        """Frames from the half second before this time, newest first."""
        with self.lock:
            return self.history.before(time)

    def stop(self):
        self.running = False
        self.thread.join(timeout=2)
