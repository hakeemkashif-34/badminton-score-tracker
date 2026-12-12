"""Detections in, rally calls out: the still tracker plus the court map."""

from badminton_tracker.referee.rally import decide_rally
from badminton_tracker.referee.still_tracker import StillShuttleTracker


class AutoReferee:
    def __init__(self, homography):
        self.homography = homography
        self.tracker = StillShuttleTracker()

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

    def update(self, detections, time):
        """A RallyCall on the frame the shuttle lands, otherwise None."""
        landing = self.tracker.update(detections, time)
        if landing is None:
            return None
        return decide_rally(self.homography, landing.contact, landing.spot)
