"""A whole game scored from fake detections: no camera, no model.

Each rally is a shuttle in the air (not detected), touching the floor,
maybe sliding, lying still for a few seconds, then being picked up.
"""

import pytest

from badminton_tracker.court.geometry import compute_homography
from badminton_tracker.detector.detector import Detection
from referee_helpers import after_air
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
    """A box whose bottom-centre (floor point) is at (x, y)."""
    return Detection(x - 5, y - 10, x + 5, y, confidence)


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

    def rally(self, landing_spot, still_seconds=3.0, slides_to=None):
        # In the air for 1 second: the detector only sees shuttles on the floor.
        for _ in range(FPS):
            self.frame([])
        # Touches the floor (seen there twice, so it has stopped falling),
        # then slides 20 px a frame to where it stops.
        x, y = landing_spot
        self.frame([shuttle_at(x, y)])
        if slides_to is not None:
            end_x, end_y = slides_to
            steps = max(1, round(max(abs(end_x - x), abs(end_y - y)) / 20))
            for step in range(steps):
                self.frame([shuttle_at(x + (end_x - x) * step / steps, y + (end_y - y) * step / steps)])
            x, y = slides_to
        # Lying on the floor, with a little detector wobble.
        for i in range(round(still_seconds * FPS)):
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
    assert match.calls[0] == "Rally to Player A: IN on Player B's half (contact: IN, 2.5 m inside; stopped: IN, 2.5 m inside; used: stopped, contact close by)."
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
    assert "Rally to Player A: OUT on Player A's half (contact: OUT, 0.6 m outside; stopped: OUT, 0.6 m outside; used: stopped, contact close by)." in match.calls
    assert "Rally to Player B: OUT on Player B's half (contact: OUT, 0.6 m outside; stopped: OUT, 0.6 m outside; used: stopped, contact close by)." in match.calls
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


def test_lands_in_then_slides_out_is_called_in():
    match = FakeMatch()

    match.rally((1300, 250), slides_to=(1430, 250))  # stops 0.9 m out

    assert match.calls == ["Rally to Player A: IN on Player B's half (contact: IN, 0.4 m inside; stopped: OUT, 0.8 m outside; used: contact, slide)."]  # stop box edge 0.85 m out
    assert match.game.score_for(Player.A) == 1


def test_lands_out_then_slides_in_is_called_out():
    match = FakeMatch()

    match.rally((1380, 250), slides_to=(1200, 250))

    assert match.calls == ["Rally to Player B: OUT on Player B's half (contact: OUT, 0.3 m outside; stopped: IN, 1.4 m inside; used: contact, slide)."]  # nearest edge 0.35 m out
    assert match.game.score_for(Player.B) == 1


def test_slides_across_the_net_uses_the_half_it_touched_first():
    match = FakeMatch()

    match.rally((600, 250), slides_to=(800, 250))  # touched Player A's half

    assert match.game.score_for(Player.B) == 1


def test_still_for_1_second_scores():
    match = FakeMatch()

    match.rally(IN_ON_B, still_seconds=1.1)

    assert len(match.calls) == 1


def test_short_stop_is_not_a_rally():
    match = FakeMatch()

    match.rally(IN_ON_B, still_seconds=0.8)

    assert match.calls == []
    assert match.game.score_for(Player.A) == 0


def test_countdown_is_shown_while_the_shuttle_is_still():
    referee = after_air(AutoReferee(compute_homography(FLAT_CORNERS_PX)))

    referee.update([shuttle_at(*IN_ON_B)], 0.0)
    referee.update([shuttle_at(*IN_ON_B)], 0.4)

    assert referee.seconds_left == pytest.approx(0.6)


def test_contact_point_is_shown_while_the_shuttle_slides():
    referee = after_air(AutoReferee(compute_homography(FLAT_CORNERS_PX)))

    referee.update([shuttle_at(1300, 250)], 0.0)
    referee.update([shuttle_at(1300, 250)], 0.05)  # touchdown
    referee.update([shuttle_at(1320, 250)], 0.1)
    referee.update([shuttle_at(1340, 250)], 0.2)  # seen again twice, so confirmed

    assert referee.contact == pytest.approx((1300, 250))
