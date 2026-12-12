"""Detections in, rally calls out: the still tracker plus the court map.

After a point (a call here, or a key press), new landings are ignored for
3 seconds. After that, a landing still needs the usual 1 second still.
"""

from badminton_tracker.referee.rally import decide_rally
from badminton_tracker.referee.still_tracker import StillShuttleTracker

COOLDOWN_SECONDS = 3.0


class AutoReferee:
    def __init__(self, homography):
        self.homography = homography
        self.tracker = StillShuttleTracker()
        self.cooldown_until = None

    @property
    def contact(self):
        """Where the shuttle first touched the floor (pixels), or None."""
        return self.tracker.contact

    @property
    def seconds_left(self):
        """Countdown while the shuttle is still, else None."""
        return self.tracker.seconds_left

    def reset_countdown(self):
        self.tracker.reset_countdown()

    def start_cooldown(self, time):
        self.cooldown_until = time + COOLDOWN_SECONDS

    def in_cooldown(self, time):
        return self.cooldown_until is not None and time < self.cooldown_until - 1e-9

    def update(self, detections, time):
        """A RallyCall on the frame the shuttle lands, otherwise None."""
        if self.in_cooldown(time):
            # Keep following the shuttle (so a scored one can't score again),
            # but never let the 1 second still start during the cooldown.
            self.tracker.reset_countdown()
            self.tracker.update(detections, time)
            self.tracker.reset_countdown()
            return None

        landing = self.tracker.update(detections, time)
        if landing is None:
            return None
        self.start_cooldown(time)
        return decide_rally(self.homography, landing.contact, landing.spot)
