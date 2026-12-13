"""Play a video file at its real speed, whatever speed the detector runs at.

A clock counts how much video time should have played, from the wall
clock, stopped while the game is paused. Each tick takes every frame
that is now due: the last one is shown and detected, the rest are
skipped. A live camera already works this way, since it keeps moving
while the detector is busy.
"""

import math


class PlaybackClock:
    def __init__(self, fps):
        self.fps = fps
        self.seconds = 0.0  # video time that should have played
        self.last_now = None

    def pause(self):
        self.last_now = None

    def frames_to_take(self, now, frames_read):
        """How many frames to take now. 0 means the next one isn't due yet."""
        if self.last_now is not None:
            self.seconds += now - self.last_now
        self.last_now = now
        frames_due = math.floor(self.seconds * self.fps + 1e-9) + 1
        return max(0, frames_due - frames_read)


def detection_rate(frames_detected, seconds):
    """Frames the detector processed per second."""
    return frames_detected / seconds
