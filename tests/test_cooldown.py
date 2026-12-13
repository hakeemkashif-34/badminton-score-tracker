"""After a point, new landings are ignored for 3 seconds.

Flat test view: 100 pixels = 1 metre. Times in seconds, 30 frames a second.
"""

import pytest

from badminton_tracker.court.geometry import compute_homography
from badminton_tracker.detector.detector import Detection
from referee_helpers import after_air
from badminton_tracker.referee.auto_referee import COOLDOWN_SECONDS, AutoReferee

FPS = 30
FLAT_CORNERS_PX = [(0, 0), (1340, 0), (1340, 518), (0, 518)]


def shuttle_at(x, y):
    """A box whose bottom-centre (floor point) is at (x, y)."""
    return Detection(x - 5, y - 10, x + 5, y, 0.9)


def feed(referee, detections, start, seconds):
    """[(time, call)] for every call made while feeding these detections."""
    calls = []
    for i in range(round(seconds * FPS)):
        t = start + i / FPS
        call = referee.update(detections, t)
        if call is not None:
            calls.append((t, call))
    return calls


@pytest.fixture
def referee():
    return after_air(AutoReferee(compute_homography(FLAT_CORNERS_PX)))


def test_cooldown_is_3_seconds():
    assert COOLDOWN_SECONDS == 3.0


def test_landing_during_the_cooldown_is_ignored(referee):
    first = feed(referee, [shuttle_at(1000, 250)], 0.0, 1.1)  # scored at t = 1.0
    feed(referee, [], 1.1, 1.2)  # picked up
    # Another shuttle lies still from 2.3 s, inside the 3 seconds after 1.0 s.
    second = feed(referee, [shuttle_at(300, 250)], 2.3, 1.6)

    assert len(first) == 1
    assert second == []


def test_after_the_cooldown_a_landing_still_needs_1_second_still(referee):
    feed(referee, [shuttle_at(1000, 250)], 0.0, 1.1)  # scored at t = 1.0, cooldown to 4.0
    feed(referee, [], 1.1, 1.2)
    calls = feed(referee, [shuttle_at(300, 250)], 2.3, 4.0)

    assert len(calls) == 1
    assert calls[0][0] == pytest.approx(5.0)


def test_no_countdown_during_the_cooldown(referee):
    feed(referee, [shuttle_at(1000, 250)], 0.0, 1.1)
    feed(referee, [], 1.1, 1.2)
    feed(referee, [shuttle_at(300, 250)], 2.3, 0.5)

    assert referee.seconds_left is None


def test_point_by_key_starts_the_cooldown(referee):
    referee.start_cooldown(10.0)

    calls = feed(referee, [shuttle_at(300, 250)], 10.0, 6.0)

    assert calls[0][0] == pytest.approx(14.0)


def test_landing_after_the_cooldown_counts_normally(referee):
    referee.start_cooldown(10.0)

    calls = feed(referee, [shuttle_at(300, 250)], 13.5, 2.0)

    assert calls[0][0] == pytest.approx(14.5)
