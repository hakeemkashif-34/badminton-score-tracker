"""Contact point or stopping point, chosen by the direction between them
in the picture.

A contact point above the stopping point (farther from the camera) is a
shuttle still in the air: the stopping point is used. A contact point
sideways from it is a real slide: the contact point is used. Close
together, the stopping point is used.

Flat test view: 100 pixels = 1 metre. y = 0 is the far sideline, y = 518
the near one, x = 670 the net. Boxes are 10 x 20 px.
"""

import pytest

from badminton_tracker.court.geometry import compute_homography
from badminton_tracker.detector.detector import Detection
from referee_helpers import after_air
from badminton_tracker.referee.auto_referee import AutoReferee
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


def test_contact_above_the_rest_point_uses_the_rest_point(homography):
    # Seen 1 m beyond the far line (in the air), resting 0.4 m inside it.
    call = call_for(homography, (700, -100), (700, 40))

    assert call.used == "stopped"
    assert call.is_in is True
    assert call.winner.name == "A"
    assert call.contact_is_in is False
    assert describe_call(call) == (
        "Rally to Player A: IN on Player B's half "
        "(contact: OUT, 1.0 m outside; stopped: IN, 0.4 m inside; "
        "used: stopped, in-air contact ignored)."
    )


def test_contact_sideways_from_the_rest_point_uses_the_contact_point(homography):
    # Lands 0.4 m inside the back line and slides 3 m past it.
    call = call_for(homography, (1300, 250), (1640, 250))

    assert call.used == "contact"
    assert call.is_in is True
    assert call.winner.name == "A"
    assert call.stop_is_in is False
    assert describe_call(call).endswith("used: contact, slide).")


def test_contact_mostly_above_with_a_little_sideways_uses_the_rest_point(homography):
    call = call_for(homography, (730, -60), (700, 40))

    assert call.used == "stopped"


def test_contact_mostly_sideways_with_a_little_above_uses_the_contact_point(homography):
    call = call_for(homography, (900, 200), (1100, 240))

    assert call.used == "contact"


def test_contact_below_the_rest_point_uses_the_contact_point(homography):
    # Touched down nearer the camera and slid away from it: not in the air.
    call = call_for(homography, (700, 300), (700, 150))

    assert call.used == "contact"


def test_contact_close_to_the_rest_point_uses_the_rest_point(homography):
    call = call_for(homography, (705, 45), (700, 40))

    assert call.used == "stopped"
    assert describe_call(call).endswith("used: stopped, contact close by).")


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
    assert calls[0].used == "stopped"
    assert calls[0].is_in is True
