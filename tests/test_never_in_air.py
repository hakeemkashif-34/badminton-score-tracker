"""A landing only counts if no shuttle was seen for at least 0.5 seconds
just before it appeared. A shuttle held in a hand is always in sight.

Flat test view: 100 pixels = 1 metre. Times in seconds, 30 frames a second.
"""

import pytest

from badminton_tracker.court.geometry import compute_homography
from badminton_tracker.detector.detector import Detection
from badminton_tracker.referee.auto_referee import (
    IN_AIR_SECONDS,
    NEVER_IN_AIR_MESSAGE,
    AutoReferee,
)

FPS = 30
FLAT_CORNERS_PX = [(0, 0), (1340, 0), (1340, 518), (0, 518)]


def shuttle_at(x, y):
    return Detection(x - 5, y - 20, x + 5, y, 0.9)


def feed(referee, detections, start, seconds):
    calls = []
    for i in range(round(seconds * FPS)):
        t = start + i / FPS
        call = referee.update(detections, t)
        if call is not None:
            calls.append((t, call))
    return calls


def carry(referee, start, seconds, x=300, y=300):
    """A shuttle moved around in a hand: seen every frame, never still."""
    for i in range(round(seconds * FPS)):
        referee.update([shuttle_at(x + (i % 2) * 40, y)], start + i / FPS)


@pytest.fixture
def referee():
    return AutoReferee(compute_homography(FLAT_CORNERS_PX))


def test_settings():
    assert IN_AIR_SECONDS == 0.5
    assert NEVER_IN_AIR_MESSAGE == "Ignored: shuttle was never in the air"


def test_shuttle_seen_the_whole_time_then_held_still_is_not_scored(referee):
    carry(referee, 0.0, 2.0)
    calls = feed(referee, [shuttle_at(300, 300)], 2.0, 2.0)  # held still before serving

    assert calls == []
    assert referee.never_in_air is True


def test_shuttle_picked_up_after_a_point_and_held_is_not_scored(referee):
    feed(referee, [], 0.0, 1.0)  # in the air
    first = feed(referee, [shuttle_at(1000, 250)], 1.0, 1.5)  # lands and is scored
    carry(referee, 2.5, 4.0)  # picked up and carried back
    held = feed(referee, [shuttle_at(300, 300)], 6.5, 2.0)

    assert len(first) == 1
    assert held == []


def test_shuttle_unseen_for_half_a_second_then_landing_is_scored(referee):
    carry(referee, 0.0, 1.0)  # held, then served
    feed(referee, [], 1.0, 0.5)  # in the air
    calls = feed(referee, [shuttle_at(1000, 250)], 1.5, 1.5)

    assert len(calls) == 1
    assert referee.never_in_air is False


def test_hand_hiding_it_for_under_half_a_second_does_not_count_as_air(referee):
    carry(referee, 0.0, 1.0)
    feed(referee, [], 1.0, 0.3)
    calls = feed(referee, [shuttle_at(300, 300)], 1.3, 2.0)

    assert calls == []


def test_after_a_pause_the_shuttle_must_be_unseen_again(referee):
    feed(referee, [], 0.0, 1.0)
    referee.reset_countdown()  # paused, e.g. for the coin toss
    calls = feed(referee, [shuttle_at(300, 300)], 1.0, 2.0)  # held when play starts

    assert calls == []
