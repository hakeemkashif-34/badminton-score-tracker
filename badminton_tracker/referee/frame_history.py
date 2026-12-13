"""Every frame from the last half second, so the referee can look back
for the moment the shuttle really touched the floor."""

from collections import deque

HISTORY_SECONDS = 0.5


class FrameHistory:
    def __init__(self, seconds=HISTORY_SECONDS):
        self.seconds = seconds
        self.frames = deque()  # (time, frame), oldest first

    def add(self, time, frame):
        self.frames.append((time, frame))
        while self.frames and self.frames[0][0] < time - self.seconds - 1e-9:
            self.frames.popleft()

    def before(self, time):
        """Frames from the half second before this time, newest first."""
        return [frame for t, frame in reversed(self.frames)
                if time - self.seconds - 1e-9 <= t < time - 1e-9]
