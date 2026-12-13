"""Who wins the rally, from where the shuttle first touched the floor.

Flat test view: 100 pixels = 1 metre, court corner 1 at pixel (0, 0).
Player A's half is x < 670 px, Player B's half is x > 670 px.
The singles court ends at x = 1340 px and y = 518 px.
"""

import pytest

from badminton_tracker.court.geometry import compute_homography
from badminton_tracker.referee.rally import decide_rally, describe_call
from badminton_tracker.rules.singles_game import Player

FLAT_CORNERS_PX = [(0, 0), (1340, 0), (1340, 518), (0, 518)]


@pytest.fixture
def homography():
    return compute_homography(FLAT_CORNERS_PX)


# IN: the player on the other half wins


def test_in_on_player_b_half_goes_to_player_a(homography):
    call = decide_rally(homography, (1000, 250), (1000, 250))

    assert call.winner == Player.A
    assert call.half == Player.B
    assert call.is_in


def test_in_on_player_a_half_goes_to_player_b(homography):
    call = decide_rally(homography, (300, 250), (300, 250))

    assert call.winner == Player.B
    assert call.half == Player.A
    assert call.is_in


# OUT: the player whose half it is closest to wins


def test_out_past_player_b_back_line_goes_to_player_b(homography):
    call = decide_rally(homography, (1400, 250), (1400, 250))

    assert not call.is_in
    assert call.half == Player.B
    assert call.winner == Player.B


def test_out_past_player_a_back_line_goes_to_player_a(homography):
    call = decide_rally(homography, (-60, 250), (-60, 250))

    assert not call.is_in
    assert call.winner == Player.A


def test_out_wide_of_player_b_half_goes_to_player_b(homography):
    assert decide_rally(homography, (1000, 600), (1000, 600)).winner == Player.B


def test_out_wide_of_player_a_half_goes_to_player_a(homography):
    assert decide_rally(homography, (200, -40), (200, -40)).winner == Player.A


# The contact point decides, not where it stopped


def test_contact_in_and_stopped_out_is_called_out(homography):
    call = decide_rally(homography, (1300, 250), (1450, 250))

    assert not call.is_in
    assert call.winner == Player.B


def test_contact_out_and_stopped_in_is_called_in(homography):
    call = decide_rally(homography, (1380, 250), (1200, 250))

    assert call.is_in
    assert call.winner == Player.A


def test_half_comes_from_where_it_stopped(homography):
    call = decide_rally(homography, (600, 250), (800, 250))

    assert call.half == Player.B
    assert call.winner == Player.A


# Line calls


def test_exactly_on_the_back_line_is_in(homography):
    call = decide_rally(homography, (1340, 250), (1340, 250))

    assert call.is_in
    assert call.winner == Player.A


def test_exactly_on_the_sideline_is_in(homography):
    assert decide_rally(homography, (300, 518), (300, 518)).is_in


def test_just_outside_the_back_line_is_out(homography):
    call = decide_rally(homography, (1341, 250), (1341, 250))

    assert not call.is_in
    assert call.winner == Player.B


def test_just_outside_the_sideline_is_out(homography):
    assert not decide_rally(homography, (300, 519), (300, 519)).is_in


def test_exactly_on_the_net_line_uses_the_half_where_it_stopped(homography):
    stopped_on_b = decide_rally(homography, (670, 250), (700, 250))
    stopped_on_a = decide_rally(homography, (670, 250), (640, 250))

    assert stopped_on_b.half == Player.B
    assert stopped_on_b.winner == Player.A
    assert stopped_on_a.half == Player.A
    assert stopped_on_a.winner == Player.B


def test_just_past_the_net_line_uses_where_it_stopped(homography):
    assert decide_rally(homography, (671, 250), (600, 250)).half == Player.A
    assert decide_rally(homography, (669, 250), (700, 250)).half == Player.B


# Distance from the nearest line


def test_distance_is_from_where_it_stopped(homography):
    call = decide_rally(homography, (1330, 250), (1200, 250))

    assert call.distance_m == pytest.approx(1.4)
    assert call.contact_distance_m == pytest.approx(0.1)


# One printed line per call


def test_describe_in_call(homography):
    call = decide_rally(homography, (1330, 250), (1330, 250))

    assert describe_call(call) == "Rally to Player A: IN on Player B's half (stopped: IN, 0.1 m inside; contact, for information: IN, 0.1 m inside)."


def test_describe_out_call(homography):
    call = decide_rally(homography, (1370, 250), (1370, 250))

    assert describe_call(call) == "Rally to Player B: OUT on Player B's half (stopped: OUT, 0.3 m outside; contact, for information: OUT, 0.3 m outside)."


def test_describe_on_the_line(homography):
    call = decide_rally(homography, (1340, 250), (1340, 250))

    assert describe_call(call) == "Rally to Player A: IN on Player B's half (stopped: IN, 0.0 m inside; contact, for information: IN, 0.0 m inside)."
