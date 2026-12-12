"""Spot a landing: the shuttle stays in one spot for 2 seconds.

Pure logic, no camera code. Feed it the detections for each frame (an
empty list when there are none) and the frame's time in seconds. Times,
not frame counts, so a slow laptop and a 60 fps video behave the same.
"""

import math
from typing import NamedTuple

STILL_SECONDS = 2.0
STILL_TOLERANCE_PX = 15
# After a landing, the shuttle must be gone or moved away this long before
# it can land again, so a shuttle left on the floor only scores once.
REARM_SECONDS = 1.0
# The detector misses the odd frame. A gap shorter than this doesn't
# restart the 2 seconds.
MAX_MISSING_SECONDS = 0.5


class Landing(NamedTuple):
    spot: tuple  # (x, y) pixel where the shuttle came to rest
    time: float


def _distance(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


class StillShuttleTracker:
    def __init__(self, still_seconds=STILL_SECONDS, tolerance_px=STILL_TOLERANCE_PX,
                 rearm_seconds=REARM_SECONDS, max_missing_seconds=MAX_MISSING_SECONDS):
        self.still_seconds = still_seconds
        self.tolerance_px = tolerance_px
        self.rearm_seconds = rearm_seconds
        self.max_missing_seconds = max_missing_seconds

        self.anchor = None  # where the shuttle stopped
        self.anchor_time = None
        self.last_seen_time = None
        self.landed_spot = None  # set after a landing until the shuttle leaves
        self.away_since = None
        self.seconds_left = None  # countdown for the camera window

    def update(self, detections, time):
        """A Landing on the frame it happens, otherwise None."""
        best = max(detections, key=lambda d: d.confidence, default=None)
        spot = best.centre if best is not None else None

        if self.landed_spot is not None:
            self._wait_for_shuttle_to_leave(spot, time)
            return None

        if spot is None:
            if self.anchor is not None and time - self.last_seen_time > self.max_missing_seconds:
                self.anchor = None
                self.seconds_left = None
            return None

        if self.anchor is None or _distance(spot, self.anchor) > self.tolerance_px:
            self.anchor = spot
            self.anchor_time = time
        self.last_seen_time = time

        still_for = time - self.anchor_time
        if still_for >= self.still_seconds - 1e-9:
            landing = Landing(self.anchor, time)
            self.landed_spot = self.anchor
            self.away_since = None
            self.anchor = None
            self.seconds_left = None
            return landing

        self.seconds_left = self.still_seconds - still_for
        return None

    def reset_countdown(self):
        """Start the 2 seconds again, for when the video was paused.
        A shuttle that already landed still can't score again."""
        self.anchor = None
        self.seconds_left = None

    def _wait_for_shuttle_to_leave(self, spot, time):
        if spot is not None and _distance(spot, self.landed_spot) <= self.tolerance_px:
            self.away_since = None
            return
        if self.away_since is None:
            self.away_since = time
        elif time - self.away_since >= self.rearm_seconds - 1e-9:
            self.landed_spot = None
