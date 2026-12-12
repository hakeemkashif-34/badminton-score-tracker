"""Spotting a landing: the shuttle sits still in one spot for 2 seconds.

Times are in seconds. Frames are fed at 30 fps unless a test says otherwise.
"""

import pytest

from badminton_tracker.detector.detector import Detection
from badminton_tracker.referee.still_tracker import StillShuttleTracker

FPS = 30


def shuttle_at(x, y, confidence=0.9, size=10):
    half = size / 2
    return Detection(x - half, y - half, x + half, y + half, confidence)


def feed(tracker, detections_per_frame, start, seconds, fps=FPS):
    """Feed the same detections for a stretch of time. Returns [(time, landing)]."""
    landings = []
    frames = round(seconds * fps)
    for i in range(frames):
        t = start + i / fps
        landing = tracker.update(detections_per_frame, t)
        if landing is not None:
            landings.append((t, landing))
    return landings


# No shuttle


def test_no_shuttle_never_lands():
    tracker = StillShuttleTracker()

    assert feed(tracker, [], 0.0, 10.0) == []
    assert tracker.seconds_left is None


# Still for 2 seconds


def test_still_for_2_seconds_is_a_landing():
    tracker = StillShuttleTracker()

    landings = feed(tracker, [shuttle_at(500, 300)], 0.0, 3.0)

    assert len(landings) == 1
    time, landing = landings[0]
    assert time == pytest.approx(2.0)
    assert landing.spot == pytest.approx((500, 300))


def test_still_for_just_under_2_seconds_is_not_a_landing():
    tracker = StillShuttleTracker()

    assert tracker.update([shuttle_at(500, 300)], 0.0) is None
    assert tracker.update([shuttle_at(500, 300)], 1.99) is None


def test_small_jitter_within_15_px_still_counts():
    tracker = StillShuttleTracker()
    wobble = [(500, 300), (510, 305), (492, 296), (505, 310), (497, 291)]

    landing = None
    for i in range(round(2.5 * FPS)):
        x, y = wobble[i % len(wobble)]
        landing = landing or tracker.update([shuttle_at(x, y)], i / FPS)

    assert landing is not None


def test_moving_more_than_15_px_restarts_the_clock():
    tracker = StillShuttleTracker()

    feed(tracker, [shuttle_at(500, 300)], 0.0, 1.5)
    # It rolls 40 px, so the 2 seconds start again at t = 1.5.
    landings = feed(tracker, [shuttle_at(540, 300)], 1.5, 3.0)

    assert len(landings) == 1
    assert landings[0][0] == pytest.approx(3.5)


def test_a_flying_shuttle_never_lands():
    tracker = StillShuttleTracker()

    landing = None
    for i in range(5 * FPS):
        landing = landing or tracker.update([shuttle_at(100 + 20 * i, 300)], i / FPS)

    assert landing is None


# Timestamps, not frame counts


@pytest.mark.parametrize("fps", [5, 30, 60])
def test_frame_rate_does_not_change_when_it_lands(fps):
    tracker = StillShuttleTracker()

    landings = feed(tracker, [shuttle_at(500, 300)], 0.0, 3.0, fps=fps)

    assert landings[0][0] == pytest.approx(2.0)


def test_uneven_gaps_between_frames():
    tracker = StillShuttleTracker()
    times = [0.0, 0.3, 0.35, 1.2, 1.25, 1.9, 2.05]

    results = [tracker.update([shuttle_at(500, 300)], t) for t in times]

    assert results[:-1] == [None] * 6
    assert results[-1] is not None


# Several shuttles


def test_uses_the_most_confident_shuttle():
    tracker = StillShuttleTracker()
    still = shuttle_at(500, 300, confidence=0.9)

    landing = None
    for i in range(round(2.5 * FPS)):
        # A weaker box jumps around elsewhere and must be ignored.
        noise = shuttle_at(100 + 50 * (i % 7), 600, confidence=0.4)
        landing = landing or tracker.update([noise, still], i / FPS)

    assert landing is not None
    assert landing.spot == pytest.approx((500, 300))


def test_order_of_detections_does_not_matter():
    tracker = StillShuttleTracker()
    best = shuttle_at(800, 200, confidence=0.8)
    other = shuttle_at(100, 100, confidence=0.3)

    landings = feed(tracker, [other, best], 0.0, 2.5)

    assert landings[0][1].spot == pytest.approx((800, 200))


# Countdown for the camera window


def test_countdown_while_still():
    tracker = StillShuttleTracker()

    tracker.update([shuttle_at(500, 300)], 10.0)
    assert tracker.seconds_left == pytest.approx(2.0)
    tracker.update([shuttle_at(500, 300)], 10.5)
    assert tracker.seconds_left == pytest.approx(1.5)


def test_no_countdown_after_a_landing():
    tracker = StillShuttleTracker()

    feed(tracker, [shuttle_at(500, 300)], 0.0, 3.0)

    assert tracker.seconds_left is None


def test_no_countdown_when_shuttle_is_gone():
    tracker = StillShuttleTracker()

    tracker.update([shuttle_at(500, 300)], 0.0)
    feed(tracker, [], 0.1, 1.0)

    assert tracker.seconds_left is None


# One landing per shuttle


def test_no_second_landing_while_shuttle_stays_put():
    tracker = StillShuttleTracker()

    landings = feed(tracker, [shuttle_at(500, 300)], 0.0, 20.0)

    assert len(landings) == 1


def test_lands_again_after_disappearing_for_1_second():
    tracker = StillShuttleTracker()

    feed(tracker, [shuttle_at(500, 300)], 0.0, 3.0)
    feed(tracker, [], 3.0, 1.2)  # picked up
    landings = feed(tracker, [shuttle_at(500, 300)], 4.2, 3.0)  # next rally lands in the same spot

    assert len(landings) == 1


def test_short_disappearance_does_not_allow_a_second_landing():
    tracker = StillShuttleTracker()

    feed(tracker, [shuttle_at(500, 300)], 0.0, 3.0)
    feed(tracker, [], 3.0, 0.5)  # the detector missed it for half a second
    landings = feed(tracker, [shuttle_at(500, 300)], 3.5, 5.0)

    assert landings == []


def test_lands_again_after_moving_away_for_1_second():
    tracker = StillShuttleTracker()

    feed(tracker, [shuttle_at(500, 300)], 0.0, 3.0)
    feed(tracker, [shuttle_at(900, 100)], 3.0, 1.2)  # carried away
    landings = feed(tracker, [shuttle_at(200, 400)], 4.2, 3.0)

    assert len(landings) == 1
    assert landings[0][1].spot == pytest.approx((200, 400))


# Missed frames


def test_a_few_missed_frames_do_not_restart_the_clock():
    tracker = StillShuttleTracker()

    feed(tracker, [shuttle_at(500, 300)], 0.0, 1.0)
    feed(tracker, [], 1.0, 0.2)  # the detector misses 6 frames
    landings = feed(tracker, [shuttle_at(500, 300)], 1.2, 2.0)

    assert landings[0][0] == pytest.approx(2.0)


def test_gone_for_a_while_restarts_the_clock():
    tracker = StillShuttleTracker()

    feed(tracker, [shuttle_at(500, 300)], 0.0, 1.5)
    feed(tracker, [], 1.5, 1.0)
    landings = feed(tracker, [shuttle_at(500, 300)], 2.5, 3.0)

    assert landings[0][0] == pytest.approx(4.5)


# Pausing for the coin toss


def test_reset_countdown_starts_the_2_seconds_again():
    tracker = StillShuttleTracker()

    feed(tracker, [shuttle_at(500, 300)], 0.0, 1.5)
    tracker.reset_countdown()
    landings = feed(tracker, [shuttle_at(500, 300)], 100.0, 3.0)

    assert landings[0][0] == pytest.approx(102.0)


def test_reset_countdown_keeps_a_landed_shuttle_from_scoring_again():
    tracker = StillShuttleTracker()

    feed(tracker, [shuttle_at(500, 300)], 0.0, 3.0)
    tracker.reset_countdown()
    landings = feed(tracker, [shuttle_at(500, 300)], 3.0, 5.0)

    assert landings == []
