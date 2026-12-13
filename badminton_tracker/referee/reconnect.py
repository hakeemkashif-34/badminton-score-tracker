"""When the live camera is lost, try to reopen it every 2 seconds, and
give up after 60 seconds. The game keeps its score the whole time."""

RETRY_SECONDS = 2.0
GIVE_UP_SECONDS = 60.0
# A camera that hasn't sent a picture for this long counts as lost.
LOST_AFTER_SECONDS = 2.0
RECONNECTING_MESSAGE = "Camera lost, reconnecting..."


def camera_lost(stopped, seconds_since_last_frame):
    return stopped or seconds_since_last_frame >= LOST_AFTER_SECONDS - 1e-9


class Reconnector:
    def __init__(self, lost_at):
        self.lost_at = lost_at
        self.next_try = lost_at + RETRY_SECONDS

    def should_try(self, now):
        """True every 2 seconds, starting 2 seconds after the camera was lost."""
        if now < self.next_try - 1e-9:
            return False
        self.next_try = now + RETRY_SECONDS
        return True

    def gave_up(self, now):
        return now - self.lost_at >= GIVE_UP_SECONDS - 1e-9
