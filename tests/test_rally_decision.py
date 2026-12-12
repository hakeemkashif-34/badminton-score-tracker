"""Who wins the rally, from where the shuttle landed.

Flat test view: 100 pixels = 1 metre, court corner 1 at pixel (0, 0).
Player A's half is x < 670 px, Player B's half is x > 670 px.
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
    call = decide_rally(homography, (1000, 250))

    assert call.winner == Player.A
    assert call.half == Player.B
    assert call.is_in


def test_in_on_player_a_half_goes_to_player_b(homography):
    call = decide_rally(homography, (300, 250))

    assert call.winner == Player.B
    assert call.half == Player.A
    assert call.is_in


def test_on_the_line_is_in(homography):
    call = decide_rally(homography, (1340, 250))

    assert call.is_in
    assert call.winner == Player.A


# OUT: the player whose half it is closest to wins


def test_out_past_player_b_back_line_goes_to_player_b(homography):
    call = decide_rally(homography, (1400, 250))

    assert not call.is_in
    assert call.half == Player.B
    assert call.winner == Player.B


def test_out_past_player_a_back_line_goes_to_player_a(homography):
    call = decide_rally(homography, (-60, 250))

    assert not call.is_in
    assert call.half == Player.A
    assert call.winner == Player.A


def test_out_wide_of_player_b_half_goes_to_player_b(homography):
    call = decide_rally(homography, (1000, 600))

    assert call.winner == Player.B


def test_out_wide_of_player_a_half_goes_to_player_a(homography):
    call = decide_rally(homography, (200, -40))

    assert call.winner == Player.A


# One printed line per call


def test_describe_in_call(homography):
    assert describe_call(decide_rally(homography, (1000, 250))) == "Rally to Player A: IN on Player B's half."


def test_describe_out_call(homography):
    assert describe_call(decide_rally(homography, (1400, 250))) == "Rally to Player B: OUT on Player B's half."
