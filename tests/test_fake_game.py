"""A whole game scored from fake detections: no camera, no model.

Each rally is a shuttle flying across the court, landing, lying still
for a few seconds, then being picked up.
"""

import pytest

from badminton_tracker.court.geometry import compute_homography
from badminton_tracker.detector.detector import Detection
from badminton_tracker.referee.auto_referee import AutoReferee
from badminton_tracker.referee.rally import describe_call
from badminton_tracker.rules.singles_game import Player, ServiceCourt, SinglesGame
from badminton_tracker.scoreboard.announcer import build_score_call

FPS = 30
FLAT_CORNERS_PX = [(0, 0), (1340, 0), (1340, 518), (0, 518)]

# Landing spots (pixels) in the flat test view.
IN_ON_B = (1000, 250)  # Player A wins
IN_ON_A = (300, 250)  # Player B wins
OUT_PAST_B = (1400, 250)  # Player B wins
OUT_PAST_A = (-60, 250)  # Player A wins


def shuttle_at(x, y, confidence=0.9):
    return Detection(x - 5, y - 5, x + 5, y + 5, confidence)


class FakeMatch:
    """Plays rallies into an AutoReferee and a SinglesGame, like run_game does."""

    def __init__(self, first_server=Player.A):
        self.referee = AutoReferee(compute_homography(FLAT_CORNERS_PX))
        self.game = SinglesGame(first_server=first_server)
        self.time = 0.0
        self.calls = []
        self.spoken = []

    def frame(self, detections):
        call = self.referee.update(detections, self.time)
        self.time += 1 / FPS
        if call is not None:
            self.calls.append(describe_call(call))
            self.game.record_rally_won_by(call.winner)
            self.spoken.append(build_score_call(self.game))

    def rally(self, landing_spot, still_seconds=3.0):
        # In flight: 1 second, moving 30 px a frame, plus a stray weak box.
        for i in range(FPS):
            self.frame([shuttle_at(100 + 30 * i, 200), shuttle_at(50, 50, confidence=0.3)])
        # Lying on the floor, with a little detector wobble.
        for i in range(round(still_seconds * FPS)):
            x, y = landing_spot
            self.frame([shuttle_at(x + (i % 3) * 3, y - (i % 2) * 4)])
        # Picked up: gone for 2 seconds.
        for _ in range(2 * FPS):
            self.frame([])


def test_player_a_wins_21_love():
    match = FakeMatch(first_server=Player.A)

    for _ in range(21):
        match.rally(IN_ON_B)

    assert match.game.score_for(Player.A) == 21
    assert match.game.score_for(Player.B) == 0
    assert match.game.winner == Player.A
    assert len(match.calls) == 21
    assert match.calls[0] == "Rally to Player A: IN on Player B's half."
    assert match.spoken[-1] == "Game. Player A wins, 21, love."


def test_close_game_with_every_kind_of_call():
    match = FakeMatch(first_server=Player.B)
    spots_for_a = [IN_ON_B, OUT_PAST_A]
    spots_for_b = [IN_ON_A, OUT_PAST_B]

    # Level to 19 all, then Player B takes the last 2 rallies: 21 to 19.
    for i in range(19):
        match.rally(spots_for_a[i % 2])
        match.rally(spots_for_b[i % 2])
    match.rally(IN_ON_A)
    match.rally(OUT_PAST_B)

    assert match.game.score_for(Player.A) == 19
    assert match.game.score_for(Player.B) == 21
    assert match.game.winner == Player.B
    assert len(match.calls) == 40
    assert "Rally to Player A: OUT on Player A's half." in match.calls
    assert "Rally to Player B: OUT on Player B's half." in match.calls
    assert match.spoken[-1] == "Game. Player B wins, 21 to 19."


def test_server_and_side_follow_each_rally():
    match = FakeMatch(first_server=Player.A)

    match.rally(IN_ON_B)  # A: 1, serves from the left
    assert match.game.server == Player.A
    assert match.game.service_court == ServiceCourt.LEFT

    match.rally(IN_ON_A)  # B: 1, serves from the left
    assert match.game.server == Player.B
    assert match.spoken[-1] == "1 all. Player B serves from the left side."

    match.rally(OUT_PAST_B)  # B: 2, serves from the right
    assert match.spoken[-1] == "2 to 1. Player B serves from the right side."


def test_shuttle_left_on_the_floor_scores_once():
    match = FakeMatch()

    match.rally(IN_ON_B, still_seconds=30.0)

    assert match.game.score_for(Player.A) == 1
    assert len(match.calls) == 1


def test_short_stop_is_not_a_rally():
    match = FakeMatch()

    match.rally(IN_ON_B, still_seconds=1.5)

    assert match.calls == []
    assert match.game.score_for(Player.A) == 0


def test_countdown_is_shown_while_the_shuttle_is_still():
    referee = AutoReferee(compute_homography(FLAT_CORNERS_PX))

    referee.update([shuttle_at(*IN_ON_B)], 0.0)
    referee.update([shuttle_at(*IN_ON_B)], 0.5)

    assert referee.seconds_left == pytest.approx(1.5)
