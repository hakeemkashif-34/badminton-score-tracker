"""The call is always made from where the shuttle stopped. The contact
point often comes from in-air frames, so it is printed for information only.

Flat test view: 100 pixels = 1 metre. y = 0 is the far sideline, y = 518
the near one, x = 670 the net. Boxes are 10 x 20 px.
"""

import pytest
from referee_helpers import after_air

from badminton_tracker.court.geometry import compute_homography
from badminton_tracker.detector.detector import Detection
from badminton_tracker.referee.auto_referee import GAME_MIN_CONFIDENCE, AutoReferee
from badminton_tracker.referee.rally import decide_rally, describe_call

FLAT_CORNERS_PX = [(0, 0), (1340, 0), (1340, 518), (0, 518)]


def shuttle_at(x, y):
    """A box whose bottom-centre (floor point) is at (x, y)."""
    return Detection(x - 5, y - 20, x + 5, y, 0.9)


@pytest.fixture
def homography():
    return compute_homography(FLAT_CORNERS_PX)


def call_for(homography, contact, stop):
    return decide_rally(homography, contact, stop, shuttle_at(*contact), shuttle_at(*stop))


def test_contact_above_the_stopping_point_is_called_from_the_stopping_point(homography):
    # Contact from an in-air frame 1 m beyond the far line, resting 0.4 m inside.
    call = call_for(homography, (700, -100), (700, 40))

    assert call.is_in is True
    assert call.winner.name == "A"
    assert call.contact_is_in is False


def test_contact_sideways_from_the_stopping_point_is_called_from_the_stopping_point(homography):
    # Contact from an in-air frame on the other side of the net, 0.4 m inside
    # the far back line there. The shuttle rests 0.5 m past the near back line.
    call = call_for(homography, (40, 250), (1390, 250))

    assert call.is_in is False
    assert call.half.name == "B"
    assert call.winner.name == "B"
    assert call.contact_is_in is True


def test_call_line_shows_the_stopping_point_and_the_contact_for_information(homography):
    call = call_for(homography, (700, -100), (700, 40))

    assert describe_call(call) == (
        "Rally to Player A: IN on Player B's half "
        "(stopped: IN, 0.4 m inside; contact, for information: OUT, 1.0 m outside)."
    )


def test_slow_fall_on_the_far_side_is_called_from_where_it_rests(homography):
    referee = after_air(AutoReferee(homography))
    # Falls so slowly near the far line that it passes the touchdown test
    # in the air, beyond the line. Then it lands and rests 0.4 m inside.
    sightings = [(700, -60), (700, -56)] + [(700, 40)] * 10
    calls = []
    for i, spot in enumerate(sightings):
        call = referee.update([shuttle_at(*spot)], i / 6)
        if call is not None:
            calls.append(call)

    assert len(calls) == 1
    assert calls[0].is_in is True
    assert referee.last_landing.contact == (700, -56)  # still drawn and printed


def test_game_detector_threshold_is_0_5():
    assert GAME_MIN_CONFIDENCE == 0.5
