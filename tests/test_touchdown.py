"""The contact point is where the shuttle touched down, not where it was
first seen in the air, and a shuttle touching a line is IN.

Flat test view: 100 pixels = 1 metre. The court runs across the picture:
y = 0 is the far sideline, y = 518 the near one, x = 1340 the right back
line. Boxes are 10 x 20 px, so half a box height is 10 px.
"""

import pytest

from badminton_tracker.court.geometry import compute_homography
from badminton_tracker.detector.detector import Detection
from referee_helpers import after_air
from badminton_tracker.referee.auto_referee import AutoReferee
from badminton_tracker.referee.rally import decide_rally
from badminton_tracker.referee.still_tracker import StillShuttleTracker

FPS = 30
FLAT_CORNERS_PX = [(0, 0), (1340, 0), (1340, 518), (0, 518)]


def shuttle_at(x, y, width=10, height=20):
    """A box whose bottom-centre (floor point) is at (x, y)."""
    return Detection(x - width / 2, y - height, x + width / 2, y, 0.9)


@pytest.fixture
def homography():
    return compute_homography(FLAT_CORNERS_PX)


# 1. Contact point = touchdown

def test_falling_then_on_the_floor_gives_the_floor_point():
    tracker = StillShuttleTracker()
    # Falling 60 px down the picture between checks, then on the floor.
    for i, y in enumerate([100, 160, 220, 280]):
        tracker.update([shuttle_at(500, y)], i / 6)
        assert tracker.contact is None  # still moving down: ignored
    tracker.update([shuttle_at(500, 281)], 4 / 6)  # moved under half a box height

    assert tracker.contact == (500, 281)


def test_a_single_sighting_is_not_yet_a_touchdown():
    tracker = StillShuttleTracker()

    tracker.update([shuttle_at(500, 300)], 0.0)

    assert tracker.contact is None


def test_falling_shuttle_near_the_far_line_is_called_from_where_it_landed(homography):
    referee = after_air(AutoReferee(homography))
    # Seen in the air beyond the far line (y < 0), lands 0.1 m inside it.
    calls = []
    for i, y in enumerate([-80, -40, 10]):
        assert referee.update([shuttle_at(700, y)], i / 6) is None
    for i in range(3, 12):
        call = referee.update([shuttle_at(700, 10)], i / 6)
        if call is not None:
            calls.append(call)

    assert len(calls) == 1
    assert calls[0].is_in is True
    assert referee.last_landing.contact == (700, 10)


def test_slides_after_touchdown_keep_the_contact_point(homography):
    referee = after_air(AutoReferee(homography))
    referee.update([shuttle_at(1000, 200)], 0.0)
    referee.update([shuttle_at(1000, 280)], 1 / 6)  # still falling
    referee.update([shuttle_at(1002, 281)], 2 / 6)  # touchdown
    for i in range(3, 6):
        referee.update([shuttle_at(1000 + i * 60, 281)], i / 6)  # slides right

    assert referee.contact == (1002, 281)


# 2. Look-back only accepts touched-down boxes

def touch_down_at_1000(referee, earlier):
    referee.update([shuttle_at(1000, 200)], 0.0, lambda t: iter(earlier))
    referee.update([shuttle_at(1000, 280)], 1 / 6, lambda t: iter(earlier))  # falling
    for i in range(2, 5):
        referee.update([shuttle_at(1000, 280)], i / 6, lambda t: iter(earlier))


def test_look_back_goes_back_while_the_box_has_stopped_falling(homography):
    referee = after_air(AutoReferee(homography))
    earlier = [  # newest first
        [shuttle_at(995, 280)],
        [shuttle_at(990, 279)],  # 995 moved only 1 px down from here: touched down
        [shuttle_at(985, 240)],  # 990 moved 39 px down from here: still falling
    ]

    touch_down_at_1000(referee, earlier)

    assert referee.contact == (995, 280)


def test_look_back_ignores_a_box_that_is_still_falling(homography):
    referee = after_air(AutoReferee(homography))
    earlier = [
        [shuttle_at(995, 280)],
        [shuttle_at(990, 250)],  # 995 moved 30 px down from here: still falling
    ]

    touch_down_at_1000(referee, earlier)

    assert referee.contact == (1000, 280)


# 3. Any part of the shuttle on the line is IN

def test_bottom_edge_touching_the_far_line_is_in(homography):
    box = shuttle_at(700, 0)  # bottom edge right on the far sideline

    call = decide_rally(homography, (700, 0), (700, 0), box, box)

    assert call.is_in is True


def test_box_fully_beyond_the_far_line_is_out(homography):
    box = shuttle_at(700, -5)  # whole bottom edge 5 cm beyond it

    call = decide_rally(homography, (700, -5), (700, -5), box, box)

    assert call.is_in is False
    assert call.distance_m == pytest.approx(0.05)


def test_bottom_edge_partly_over_the_back_line_is_in(homography):
    box = shuttle_at(1343, 250)  # centre 3 cm out, left end 2 cm in

    call = decide_rally(homography, (1343, 250), (1343, 250), box, box)

    assert call.is_in is True


def test_bottom_edge_fully_past_the_back_line_is_out(homography):
    box = shuttle_at(1350, 250)  # left end 5 cm out

    call = decide_rally(homography, (1350, 250), (1350, 250), box, box)

    assert call.is_in is False
    assert call.distance_m == pytest.approx(0.05)
