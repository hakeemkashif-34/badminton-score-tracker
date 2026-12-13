"""Detections in, rally calls out: the still tracker plus the court map.

1. Boxes whose floor point is more than 4 m outside the court (or the
   limit given) are ignored, so the couch and other things off the court
   are never a shuttle. A small taped court stretches distances, so the
   limit is generous.
2. The contact point is the touchdown: the first sighting where the
   shuttle has stopped moving down the picture (see still_tracker). The
   frames just before it are then checked for an earlier sighting within
   the slide radius (5 m, or the radius given) that passes the same
   touchdown test. The earliest one becomes the contact point.
3. The contact point is only kept if the shuttle is seen within the slide
   radius of it in at least 2 of the next 5 frames checked. Otherwise it
   is forgotten, but the 1 second still keeps counting from when the
   shuttle stopped, and the call waits until a contact point is
   confirmed. Once kept, it stays until the landing is called, however
   far the shuttle slides, unless the shuttle is gone for more than
   1 second.
4. A landing only counts if no shuttle was seen for at least 0.5 seconds
   just before it appeared: a real shot is in the air, where the detector
   can't see it. A shuttle in sight the whole time, like one picked up and
   held before serving, is never scored. After a pause (or at the start),
   the shuttle must be unseen for 0.5 seconds again.

After a point (a call here, or a key press), new landings are ignored for
3 seconds. After that, a landing still needs the usual 1 second still.
"""

import math

from badminton_tracker.court.geometry import metres_outside_court, pixel_to_court
from badminton_tracker.referee.rally import decide_rally
from badminton_tracker.referee.still_tracker import StillShuttleTracker, floor_point, touched_down

COOLDOWN_SECONDS = 3.0
# run_game's detector threshold. A shuttle held in a hand was seen at 0.41;
# shuttles on the floor are 0.67 to 0.85.
GAME_MIN_CONFIDENCE = 0.5
IN_AIR_SECONDS = 0.5
NEVER_IN_AIR_MESSAGE = "Ignored: shuttle was never in the air"
MAX_OUTSIDE_COURT_M = 4.0
# A small taped court stretches court metres, so the radius is generous.
SLIDE_RADIUS_M = 5.0
CONFIRM_CHECKS = 5
CONFIRM_HITS = 2


def ignored_message(distance_m, limit_m):
    return f"Ignored: shuttle {distance_m:.1f} m outside (limit {limit_m:g} m)"


def describe_timings(still_s, look_back_s, stop_to_call_s):
    return (f"Times: still {still_s:.1f} s, look-back {look_back_s:.1f} s, "
            f"stop to call {stop_to_call_s:.1f} s")


class Throttle:
    """True at most once per second, for printing."""

    def __init__(self, seconds=1.0):
        self.seconds = seconds
        self.last = None

    def ready(self, now):
        if self.last is not None and now - self.last < self.seconds - 1e-9:
            return False
        self.last = now
        return True


class AutoReferee:
    def __init__(self, homography, max_out_m=MAX_OUTSIDE_COURT_M, slide_radius_m=SLIDE_RADIUS_M):
        self.homography = homography
        self.max_out_m = max_out_m
        self.slide_radius_m = slide_radius_m
        self.last_landing = None  # the Landing behind the last call
        self.tracker = StillShuttleTracker()
        self.cooldown_until = None
        self.unseen_since = None  # first check with no shuttle, in the current run of them
        self.from_air = False  # the shuttle now in sight appeared after 0.5 s unseen
        self.never_in_air = False  # a landing was held back this check: it never left sight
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
        """For a pause: start the count again, and the shuttle must be
        unseen for 0.5 seconds again before a landing counts."""
        self.tracker.reset_countdown()
        self.pending = None
        self.unseen_since = None
        self.from_air = False

    def watch_for_air(self, detections, time):
        if not detections:
            if self.unseen_since is None:
                self.unseen_since = time
            return
        if self.unseen_since is not None and time - self.unseen_since >= IN_AIR_SECONDS - 1e-9:
            self.from_air = True
        self.unseen_since = None

    def start_cooldown(self, time):
        self.cooldown_until = time + COOLDOWN_SECONDS

    def in_cooldown(self, time):
        return self.cooldown_until is not None and time < self.cooldown_until - 1e-9

    def split_by_court(self, detections):
        """(boxes within the limit of the court, how far outside the most
        confident ignored box is, or None if none was ignored)."""
        kept, ignored = [], []
        for d in detections:
            outside = metres_outside_court(*pixel_to_court(self.homography, floor_point(d)))
            if outside <= self.max_out_m + 1e-9:
                kept.append(d)
            else:
                ignored.append((d.confidence, outside))
        return kept, (max(ignored)[1] if ignored else None)

    def near_court(self, detections):
        """Only the boxes within the limit of the court."""
        return self.split_by_court(detections)[0]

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
        self.watch_for_air(detections, time)
        self.never_in_air = False

        if self.in_cooldown(time):
            # Keep following the shuttle (so a scored one can't score again),
            # but never let the 1 second still start during the cooldown.
            self.tracker.reset_countdown()
            self.pending = None
            self.tracker.update(detections, time)
            self.tracker.reset_countdown()
            return None

        forgot = False
        if self.pending is not None:
            self.checks += 1
            if any(self.metres_apart(floor_point(d), self.pending) <= self.slide_radius_m
                   for d in detections):
                self.hits += 1
            if self.hits >= CONFIRM_HITS:
                self.pending = None
            elif self.checks >= CONFIRM_CHECKS:
                # Forget the contact, but not when the shuttle stopped: the
                # next detection starts a new contact point.
                self.pending = None
                self.tracker.contact_box = None
                forgot = True

        had_contact = self.tracker.contact is not None
        confirmed = had_contact and self.pending is None
        # Only call with a confirmed contact point, from a shuttle that was in the air.
        landing = self.tracker.update(detections, time, can_land=confirmed and self.from_air)
        if confirmed and not self.from_air and self.tracker.seconds_left == 0.0:
            self.never_in_air = True  # would have landed, but it never left sight
        if forgot:
            self.tracker.contact_box = None  # this frame's sighting doesn't start a new one
        if self.tracker.contact is None:
            self.pending = None  # the tracker lost it

        if not had_contact and self.tracker.contact is not None:
            # Touchdown: look back, then wait for confirmation.
            self.pending, self.checks, self.hits = self.tracker.contact, 0, 0
            if earlier_detections is not None:
                self.tracker.contact_box = self.look_back(self.tracker.contact_box,
                                                          earlier_detections(time))

        if landing is None:
            return None
        self.last_landing = landing
        self.from_air = False  # the next landing needs the shuttle in the air again
        self.start_cooldown(time)
        return decide_rally(self.homography, landing.contact, landing.spot,
                            landing.contact_box, landing.spot_box)

    def look_back(self, first, earlier):
        """The box of the earliest touchdown before the first one, within the
        slide radius. Goes back frame by frame: a sighting counts if it had
        stopped moving down since the frame before it. Stops at the first
        frame that fails or has no sighting."""
        first_spot = floor_point(first)
        contact = first
        newer = None  # the sighting in the newer frame, waiting for its test
        for detections in earlier:
            near = [d for d in detections
                    if self.metres_apart(floor_point(d), first_spot) <= self.slide_radius_m]
            older = max(near, key=lambda d: d.confidence, default=None)
            if newer is not None:
                if older is None or not touched_down(older, newer):
                    break
                contact = newer
            if older is None:
                break
            newer = older
        return contact
