"""Spot a landing, and where the shuttle first touched the floor.

Pure logic, no camera code. Feed it the detections for each frame (an
empty list when there are none) and the frame's time in seconds. Times,
not frame counts, so a slow laptop and a 60 fps video behave the same.

The detector also sees shuttles still in the air, falling down the
picture. The contact point is the touchdown: the first sighting that has
moved down the picture by less than half its box height since the one
before. Earlier sightings, still falling, are ignored. The shuttle is
then followed as it slides or bounces, and the landing is confirmed once
it has stayed still for 1 second, wherever it ends up. The call is made
from the contact point.
"""

import math
from typing import NamedTuple

STILL_SECONDS = 1.0
STILL_TOLERANCE_PX = 15
# A big box (a shuttle near the camera) wobbles more, so it may move up to
# half its own size and still count as still.
STILL_TOLERANCE_BOX_FRACTION = 0.5
# After a landing, the shuttle must be gone or moved away this long before
# it can land again, so a shuttle left on the floor only scores once.
REARM_SECONDS = 1.0
# The detector misses the odd frame. A gap shorter than this doesn't
# restart the count.
MAX_MISSING_SECONDS = 0.5
# A fast sliding shuttle can be missed for longer. The contact point is
# only forgotten once the shuttle has been gone for more than this.
CONTACT_MISSING_SECONDS = 1.0
# Touchdown: moved down the picture by less than this part of the box height.
TOUCHDOWN_BOX_FRACTION = 0.5


class Landing(NamedTuple):
    contact: tuple  # (x, y) pixel where the shuttle first touched the floor
    spot: tuple  # (x, y) pixel where it came to rest
    time: float
    stopped_at: float  # when it stopped moving: the 1 second still counts from here
    contact_box: object = None  # the shuttle's box at the contact point
    spot_box: object = None  # the shuttle's box where it came to rest


def floor_point(detection):
    """Where a shuttle touches the floor: the bottom-centre of its box."""
    return ((detection.x1 + detection.x2) / 2, detection.y2)


def touched_down(before, now):
    """True if the shuttle moved down the picture by less than half its box
    height between these two sightings, so it is no longer falling."""
    moved_down = floor_point(now)[1] - floor_point(before)[1]
    return moved_down < TOUCHDOWN_BOX_FRACTION * (now.y2 - now.y1)


def box_size(detection):
    return max(detection.x2 - detection.x1, detection.y2 - detection.y1)


def _distance(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


class StillShuttleTracker:
    def __init__(self, still_seconds=STILL_SECONDS, tolerance_px=STILL_TOLERANCE_PX,
                 rearm_seconds=REARM_SECONDS, max_missing_seconds=MAX_MISSING_SECONDS):
        self.still_seconds = still_seconds
        self.tolerance_px = tolerance_px
        self.rearm_seconds = rearm_seconds
        self.max_missing_seconds = max_missing_seconds

        self.contact_box = None  # the box at touchdown, kept until the next rally starts
        self.last_seen = None  # the last sighting, for the touchdown test
        self.anchor = None  # where the shuttle stopped
        self.anchor_box = None
        self.anchor_time = None
        self.last_seen_time = None
        self.landed_spot = None  # set after a landing until the shuttle leaves
        self.away_since = None
        self.seconds_left = None  # countdown for the camera window

    @property
    def contact(self):
        """Where the shuttle touched down (pixels), or None."""
        return floor_point(self.contact_box) if self.contact_box is not None else None

    def update(self, detections, time, can_land=True):
        """A Landing on the frame it is confirmed, otherwise None. With
        can_land False the still time keeps counting, but it waits to land."""
        best = max(detections, key=lambda d: d.confidence, default=None)
        spot = floor_point(best) if best is not None else None
        tolerance = self.tolerance_px
        if best is not None:
            tolerance = max(tolerance, STILL_TOLERANCE_BOX_FRACTION * box_size(best))

        if self.landed_spot is not None:
            self._wait_for_shuttle_to_leave(spot, time, tolerance)
            return None

        if self.last_seen_time is not None:
            missing = time - self.last_seen_time
            if missing > self.max_missing_seconds + 1e-9:
                self.anchor = None
                self.seconds_left = None
            if missing > CONTACT_MISSING_SECONDS + 1e-9:
                self.contact_box = None

        if spot is None:
            return None

        if self.contact_box is None and self.last_seen is not None \
                and time - self.last_seen_time <= self.max_missing_seconds + 1e-9 \
                and touched_down(self.last_seen, best):
            self.contact_box = best
        if self.anchor is None or _distance(spot, self.anchor) > tolerance:
            self.anchor = spot
            self.anchor_box = best
            self.anchor_time = time
        self.last_seen = best
        self.last_seen_time = time

        still_for = time - self.anchor_time
        if still_for >= self.still_seconds - 1e-9 and can_land and self.contact_box is not None:
            landing = Landing(self.contact, self.anchor, time, self.anchor_time,
                              self.contact_box, self.anchor_box)
            self.landed_spot = self.anchor
            self.away_since = None
            self.anchor = None
            self.seconds_left = None
            return landing

        self.seconds_left = max(0.0, self.still_seconds - still_for)
        return None

    def reset_countdown(self):
        """Start the count again, for when the video was paused.
        A shuttle that already landed still can't score again."""
        self.anchor = None
        self.seconds_left = None
        if self.landed_spot is None:
            self.contact_box = None

    def _wait_for_shuttle_to_leave(self, spot, time, tolerance):
        if spot is not None and _distance(spot, self.landed_spot) <= tolerance:
            self.away_since = None
            return
        if self.away_since is None:
            self.away_since = time
        elif time - self.away_since >= self.rearm_seconds - 1e-9:
            self.landed_spot = None
            self.contact_box = None  # the next touchdown starts a new rally
