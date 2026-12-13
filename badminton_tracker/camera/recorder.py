"""Record the raw video (no lines or text drawn on it) to an mp4 file.

Uses H.264 (avc1) so the file opens in QuickTime. Falls back to mp4v
only if this OpenCV build can't write H.264.
"""

from datetime import datetime
from pathlib import Path

import cv2

RECORDINGS_FOLDER = Path("recordings")
CODECS = ["avc1", "mp4v"]


def open_writer(path, fps, frame_size):
    """(writer, codec name) using the first codec that works."""
    for codec in CODECS:
        writer = cv2.VideoWriter(
            str(path), cv2.VideoWriter_fourcc(*codec), fps, frame_size
        )
        if writer.isOpened():
            return writer, codec
        writer.release()
    raise RuntimeError(f"Can't write video with any of these codecs: {CODECS}")


class Recorder:
    def __init__(self, folder=RECORDINGS_FOLDER):
        self.folder = Path(folder)
        self.writer = None
        self.path = None
        self.codec = None

    @property
    def is_recording(self):
        return self.writer is not None

    def start(self, fps, frame_size, path=None):
        """Start recording, to path if given, else to a new date-time name in the folder."""
        if path is None:
            name = datetime.now().strftime("%Y-%m-%d_%H-%M-%S") + ".mp4"
            path = self.folder / name
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.writer, self.codec = open_writer(self.path, fps, frame_size)
        print(f"Recording to {self.path} ({self.codec})")
        return self.path

    def write(self, frame):
        if self.writer is not None:
            self.writer.write(frame)

    def stop(self):
        if self.writer is not None:
            self.writer.release()
            print(f"Saved {self.path}")
        self.writer = None

    def toggle(self, fps, frame_size):
        if self.is_recording:
            self.stop()
        else:
            self.start(fps, frame_size)
