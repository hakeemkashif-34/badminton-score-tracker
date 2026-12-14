"""Landing events now also say where on the court the shuttle stopped, and
which line it went past when it was OUT. That is only for the match history
and the report: who wins the rally still comes from the side and the call."""

import pytest

from badminton_tracker.court.geometry import COURT_LENGTH_M, COURT_WIDTH_M
from badminton_tracker.history.match_record import out_line
from badminton_tracker.referee.rally import RallyCall
from badminton_tracker.rules.singles_game import Player
from badminton_tracker.services.events import decode, encode, landing_event, landing_winner


def call(half, is_in):
    winner = (Player.B if half == Player.A else Player.A) if is_in else half
    return RallyCall(winner, half, is_in, 0.4, is_in, 0.4)


def test_landing_without_a_spot_is_the_same_as_before():
    event = landing_event(call(Player.B, True), 12.5)

    assert event == {"type": "landing", "side": "B", "call": "IN", "distance_m": 0.4, "time": 12.5}


def test_landing_with_a_spot_has_its_court_position():
    event = landing_event(call(Player.B, True), 12.5, spot_m=(9.2, 2.1))

    assert event["x_m"] == pytest.approx(9.2)
    assert event["y_m"] == pytest.approx(2.1)
    assert event["line"] == ""  # IN: no line passed


def test_out_landing_says_which_line_it_went_past():
    event = landing_event(call(Player.B, False), 3.0, spot_m=(COURT_LENGTH_M + 0.3, 2.0))

    assert event["call"] == "OUT"
    assert event["line"] == "back line"


def test_spot_never_changes_who_wins_the_rally():
    for half in Player:
        for is_in in (True, False):
            plain = landing_event(call(half, is_in), 1.0)
            with_spot = landing_event(call(half, is_in), 1.0, spot_m=(-1.0, 7.0))
            assert landing_winner(plain) == landing_winner(with_spot)


def test_landing_with_a_spot_goes_through_redis_as_json():
    event = landing_event(call(Player.A, False), 2.0, spot_m=(-0.5, 2.0), stop_to_call_s=0.1)

    assert decode(encode(event)) == event


@pytest.mark.parametrize("x_m, y_m, line", [
    (-0.4, 2.0, "back line"),                      # past Player A's back line
    (COURT_LENGTH_M + 0.4, 2.0, "back line"),      # past Player B's back line
    (3.0, -0.3, "far sideline"),
    (10.0, COURT_WIDTH_M + 0.3, "near sideline"),
    (-0.4, -0.3, "back line and far sideline"),    # a corner: past both
    (COURT_LENGTH_M + 0.2, COURT_WIDTH_M + 0.6, "back line and near sideline"),
    (3.0, 2.0, ""),                                # inside: no line
    (0.0, 0.0, ""),                                # on the line is IN
])
def test_out_line(x_m, y_m, line):
    assert out_line(x_m, y_m) == line
