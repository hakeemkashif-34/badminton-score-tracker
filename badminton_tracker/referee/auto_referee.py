"""Detections in, rally calls out: the still tracker plus the court map.

1. Boxes whose floor point is more than 1 m outside the court are ignored,
   so the couch and other things off the court are never a shuttle.
2. When a shuttle is first seen on the floor, the frames just before it
   are checked (with a lower confidence threshold) for an earlier sighting
   within 1 m. The earliest one becomes the contact point.
3. The contact point is only kept if the shuttle is seen near it in at
   least 2 of the next 5 frames checked. Otherwise it is forgotten.

After a point (a call here, or a key press), new landings are ignored for
3 seconds. After that, a landing still needs the usual 1 second still.
"""

import math

from badminton_tracker.court.geometry import COURT_LENGTH_M, COURT_WIDTH_M, pixel_to_court
from badminton_tracker.referee.rally import decide_rally
from badminton_tracker.referee.still_tracker import StillShuttleTracker, floor_point

COOLDOWN_SECONDS = 3.0
MAX_OUTSIDE_COURT_M = 1.0
LOOK_BACK_DISTANCE_M = 1.0
CONFIRM_DISTANCE_M = 1.0
CONFIRM_CHECKS = 5
CONFIRM_HITS = 2


def metres_outside_court(x_m, y_m):
    """0 on or inside the court, otherwise the distance to its boundary."""
    dx = max(0.0, -x_m, x_m - COURT_LENGTH_M)
    dy = max(0.0, -y_m, y_m - COURT_WIDTH_M)
    return math.hypot(dx, dy)


class AutoReferee:
    def __init__(self, homography):
        self.homography = homography
        self.tracker = StillShuttleTracker()
        self.cooldown_until = None
        self.pending = None  # first floor spot, until 2 of the next 5 checks confirm it
        self.checks = 0
        self.hits = 0

    @property
    def contact(self):
        """Where the shuttle first touched the floor (pixels), or None
        until it is confirmed."""
        return None if self.pending is not None else self.tracker.contact

    @property
    def seconds_left(self):
        """Countdown while the shuttle is still, else None."""
        return self.tracker.seconds_left

    def reset_countdown(self):
        self.tracker.reset_countdown()
        self.pending = None

    def start_cooldown(self, time):
        self.cooldown_until = time + COOLDOWN_SECONDS

    def in_cooldown(self, time):
        return self.cooldown_until is not None and time < self.cooldown_until - 1e-9

    def near_court(self, detections):
        """Only the boxes whose floor point is within 1 m of the court."""
        return [d for d in detections
                if metres_outside_court(*pixel_to_court(self.homography, floor_point(d)))
                <= MAX_OUTSIDE_COURT_M + 1e-9]

    def metres_apart(self, a, b):
        a_m = pixel_to_court(self.homography, a)
        b_m = pixel_to_court(self.homography, b)
        return math.hypot(a_m[0] - b_m[0], a_m[1] - b_m[1])

    def update(self, detections, time, earlier_detections=None):
        """A RallyCall on the frame the shuttle lands, otherwise None.

        earlier_detections(time), if given, returns the detections for the
        frames before this time, newest first. It is only called when a
        shuttle is first seen on the floor.
        """
        detections = self.near_court(detections)

        if self.in_cooldown(time):
            # Keep following the shuttle (so a scored one can't score again),
            # but never let the 1 second still start during the cooldown.
            self.reset_countdown()
            self.tracker.update(detections, time)
            self.tracker.reset_countdown()
            return None

        had_contact = self.tracker.contact is not None
        landing = self.tracker.update(detections, time)
        if self.tracker.contact is None:
            self.pending = None  # the tracker lost it

        if not had_contact and self.tracker.contact is not None:
            # First seen on the floor: look back, then wait for confirmation.
            first = self.tracker.contact
            self.pending, self.checks, self.hits = first, 0, 0
            if earlier_detections is not None:
                self.tracker.contact = self.look_back(first, earlier_detections(time))
        elif self.pending is not None:
            self.checks += 1
            if any(self.metres_apart(floor_point(d), self.pending) <= CONFIRM_DISTANCE_M
                   for d in detections):
                self.hits += 1
            if self.hits >= CONFIRM_HITS:
                self.pending = None
            elif self.checks >= CONFIRM_CHECKS:
                self.reset_countdown()  # forget it and wait for the next detection
                return None

        if landing is None:
            return None
        self.pending = None
        self.start_cooldown(time)
        return decide_rally(self.homography, landing.contact, landing.spot)

    def look_back(self, first, earlier):
        """The earliest floor spot within 1 m of the first one, going back
        frame by frame until a frame doesn't have one."""
        contact = first
        for detections in earlier:
            near = [d for d in detections
                    if self.metres_apart(floor_point(d), first) <= LOOK_BACK_DISTANCE_M]
            if not near:
                break
            contact = floor_point(max(near, key=lambda d: d.confidence))
        return contact
