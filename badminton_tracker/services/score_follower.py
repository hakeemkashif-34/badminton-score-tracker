"""What the detector needs from the score events.

    Before the coin toss    paused: the video waits and nothing is detected
    Toss, replay start or
    picked-up game          play starts, and the 1 second still starts afresh
    Point by key            new landings are ignored for 3 seconds, as after a call
"""


class ScoreFollower:
    def __init__(self, referee):
        self.referee = referee
        self.waiting_for_toss = True

    def on_score(self, event, frame_time):
        """Follow one score event. Returns the toss or replay message to show, or None."""
        if event["cause"] == "key":
            self.referee.start_cooldown(frame_time)
        if self.waiting_for_toss and not event["waiting_for_toss"]:
            self.referee.reset_countdown()  # the video was paused
        self.waiting_for_toss = event["waiting_for_toss"]
        if event["cause"] in ("toss", "replay"):
            return event["toss"]
        return None
