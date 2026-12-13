"""Spotting a landing: where the shuttle first touched the floor, confirmed
once it has stayed still for 1 second wherever it ended up.

Times are in seconds. Frames are fed at 30 fps unless a test says otherwise.
A shuttle's floor point is the bottom-centre of its box.
"""

import pytest

from badminton_tracker.detector.detector import Detection
from badminton_tracker.referee.still_tracker import StillShuttleTracker, floor_point

FPS = 30


def shuttle_at(x, y, confidence=0.9, size=10):
    """A box whose bottom-centre (floor point) is at (x, y)."""
    half = size / 2
    return Detection(x - half, y - size, x + half, y, confidence)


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


def slide(tracker, start_spot, end_spot, start, seconds, fps=FPS):
    """The shuttle moves in a straight line from start_spot to end_spot."""
    landings = []
    frames = round(seconds * fps)
    for i in range(frames):
        share = i / max(frames - 1, 1)
        x = start_spot[0] + (end_spot[0] - start_spot[0]) * share
        y = start_spot[1] + (end_spot[1] - start_spot[1]) * share
        t = start + i / fps
        landing = tracker.update([shuttle_at(x, y)], t)
        if landing is not None:
            landings.append((t, landing))
    return landings


def touch_down(tracker, spot, start):
    """Seen twice at spot, just before start: not moving down, so touched down."""
    for i in (2, 1):
        tracker.update([shuttle_at(*spot)], start - i / FPS)


# Floor point


def test_floor_point_is_the_bottom_centre_of_the_box():
    assert floor_point(Detection(10.0, 20.0, 30.0, 60.0, 0.9)) == (20.0, 60.0)


# No shuttle


def test_no_shuttle_never_lands():
    tracker = StillShuttleTracker()

    assert feed(tracker, [], 0.0, 10.0) == []
    assert tracker.seconds_left is None
    assert tracker.contact is None


# Still for 1 second


def test_still_for_1_second_is_a_landing():
    tracker = StillShuttleTracker()

    landings = feed(tracker, [shuttle_at(500, 300)], 0.0, 2.0)

    assert len(landings) == 1
    time, landing = landings[0]
    assert time == pytest.approx(1.0)
    assert landing.spot == pytest.approx((500, 300))
    assert landing.contact == pytest.approx((500, 300))


def test_still_for_just_under_1_second_is_not_a_landing():
    tracker = StillShuttleTracker()

    assert tracker.update([shuttle_at(500, 300)], 0.0) is None
    assert tracker.update([shuttle_at(500, 300)], 0.99) is None


def test_small_jitter_within_15_px_still_counts():
    tracker = StillShuttleTracker()
    wobble = [(500, 300), (510, 305), (492, 296), (505, 310), (497, 291)]

    landing = None
    for i in range(round(1.5 * FPS)):
        x, y = wobble[i % len(wobble)]
        landing = landing or tracker.update([shuttle_at(x, y)], i / FPS)

    assert landing is not None


def test_moving_more_than_15_px_restarts_the_clock():
    tracker = StillShuttleTracker()

    feed(tracker, [shuttle_at(500, 300)], 0.0, 0.5)
    # It slides 40 px, so the 1 second starts again at t = 0.5.
    landings = feed(tracker, [shuttle_at(540, 300)], 0.5, 2.0)

    assert len(landings) == 1
    assert landings[0][0] == pytest.approx(1.5)


# Timestamps, not frame counts


@pytest.mark.parametrize("fps", [5, 30, 60])
def test_frame_rate_does_not_change_when_it_lands(fps):
    tracker = StillShuttleTracker()

    landings = feed(tracker, [shuttle_at(500, 300)], 0.0, 2.0, fps=fps)

    assert landings[0][0] == pytest.approx(1.0)


def test_uneven_gaps_between_frames():
    tracker = StillShuttleTracker()
    times = [0.0, 0.15, 0.2, 0.6, 0.65, 0.95, 1.05]

    results = [tracker.update([shuttle_at(500, 300)], t) for t in times]

    assert results[:-1] == [None] * 6
    assert results[-1] is not None


# Contact point: where it first touched the floor


def test_contact_is_where_it_first_appeared_not_where_it_stopped():
    tracker = StillShuttleTracker()

    touch_down(tracker, (500, 300), 0.0)
    slide(tracker, (500, 300), (800, 320), 0.0, 0.5)
    landings = feed(tracker, [shuttle_at(800, 320)], 0.5, 2.0)

    landing = landings[0][1]
    assert landing.contact == pytest.approx((500, 300))
    assert landing.spot == pytest.approx((800, 320))


def test_contact_is_kept_while_it_slides_and_bounces():
    tracker = StillShuttleTracker()

    touch_down(tracker, (500, 300), 0.0)
    slide(tracker, (500, 300), (600, 300), 0.0, 0.3)
    slide(tracker, (600, 300), (560, 360), 0.3, 0.3)

    assert tracker.contact == pytest.approx((500, 300))


def test_contact_resets_when_the_shuttle_is_gone_before_landing():
    tracker = StillShuttleTracker()

    feed(tracker, [shuttle_at(500, 300)], 0.0, 0.5)
    feed(tracker, [], 0.5, 1.0)
    landings = feed(tracker, [shuttle_at(900, 100)], 1.5, 2.0)

    assert landings[0][1].contact == pytest.approx((900, 100))


def test_new_contact_after_the_last_landing_was_scored():
    tracker = StillShuttleTracker()

    feed(tracker, [shuttle_at(500, 300)], 0.0, 2.0)
    feed(tracker, [], 2.0, 1.2)  # picked up
    touch_down(tracker, (200, 400), 3.2)
    slide(tracker, (200, 400), (260, 400), 3.2, 0.3)
    landings = feed(tracker, [shuttle_at(260, 400)], 3.5, 2.0)

    assert landings[0][1].contact == pytest.approx((200, 400))


def test_contact_stays_on_screen_while_the_scored_shuttle_lies_there():
    tracker = StillShuttleTracker()

    touch_down(tracker, (500, 300), 0.0)
    slide(tracker, (500, 300), (540, 300), 0.0, 0.3)
    feed(tracker, [shuttle_at(540, 300)], 0.3, 3.0)

    assert tracker.contact == pytest.approx((500, 300))


# Several shuttles


def test_uses_the_most_confident_shuttle():
    tracker = StillShuttleTracker()
    still = shuttle_at(500, 300, confidence=0.9)

    landing = None
    for i in range(round(1.5 * FPS)):
        # A weaker box jumps around elsewhere and must be ignored.
        noise = shuttle_at(100 + 50 * (i % 7), 600, confidence=0.4)
        landing = landing or tracker.update([noise, still], i / FPS)

    assert landing is not None
    assert landing.spot == pytest.approx((500, 300))


def test_order_of_detections_does_not_matter():
    tracker = StillShuttleTracker()
    best = shuttle_at(800, 200, confidence=0.8)
    other = shuttle_at(100, 100, confidence=0.3)

    landings = feed(tracker, [other, best], 0.0, 1.5)

    assert landings[0][1].spot == pytest.approx((800, 200))


# Countdown for the camera window


def test_countdown_while_still():
    tracker = StillShuttleTracker()

    tracker.update([shuttle_at(500, 300)], 10.0)
    assert tracker.seconds_left == pytest.approx(1.0)
    tracker.update([shuttle_at(500, 300)], 10.4)
    assert tracker.seconds_left == pytest.approx(0.6)


def test_no_countdown_after_a_landing():
    tracker = StillShuttleTracker()

    feed(tracker, [shuttle_at(500, 300)], 0.0, 2.0)

    assert tracker.seconds_left is None


def test_no_countdown_when_shuttle_is_gone():
    tracker = StillShuttleTracker()

    tracker.update([shuttle_at(500, 300)], 0.0)
    feed(tracker, [], 0.1, 1.0)

    assert tracker.seconds_left is None


# No double scoring


def test_no_second_landing_while_shuttle_stays_put():
    tracker = StillShuttleTracker()

    landings = feed(tracker, [shuttle_at(500, 300)], 0.0, 20.0)

    assert len(landings) == 1


def test_lands_again_after_disappearing_for_1_second():
    tracker = StillShuttleTracker()

    feed(tracker, [shuttle_at(500, 300)], 0.0, 2.0)
    feed(tracker, [], 2.0, 1.2)  # picked up
    landings = feed(tracker, [shuttle_at(500, 300)], 3.2, 2.0)  # next rally lands in the same spot

    assert len(landings) == 1


def test_short_disappearance_does_not_allow_a_second_landing():
    tracker = StillShuttleTracker()

    feed(tracker, [shuttle_at(500, 300)], 0.0, 2.0)
    feed(tracker, [], 2.0, 0.5)  # the detector missed it for half a second
    landings = feed(tracker, [shuttle_at(500, 300)], 2.5, 5.0)

    assert landings == []


def test_lands_again_after_moving_away_for_1_second():
    tracker = StillShuttleTracker()

    feed(tracker, [shuttle_at(500, 300)], 0.0, 2.0)
    feed(tracker, [shuttle_at(900, 100)], 2.0, 1.2)  # kicked away
    landings = feed(tracker, [shuttle_at(200, 400)], 3.2, 2.0)

    assert len(landings) == 1
    assert landings[0][1].spot == pytest.approx((200, 400))


# Missed frames


def test_a_few_missed_frames_do_not_restart_the_clock():
    tracker = StillShuttleTracker()

    feed(tracker, [shuttle_at(500, 300)], 0.0, 0.5)
    feed(tracker, [], 0.5, 0.2)  # the detector misses 6 frames
    landings = feed(tracker, [shuttle_at(500, 300)], 0.7, 1.0)

    assert landings[0][0] == pytest.approx(1.0)


def test_gone_for_a_while_restarts_the_clock():
    tracker = StillShuttleTracker()

    feed(tracker, [shuttle_at(500, 300)], 0.0, 0.8)
    feed(tracker, [], 0.8, 1.0)
    landings = feed(tracker, [shuttle_at(500, 300)], 1.8, 2.0)

    assert landings[0][0] == pytest.approx(2.8)


# Pausing for the coin toss


def test_reset_countdown_starts_the_1_second_again():
    tracker = StillShuttleTracker()

    feed(tracker, [shuttle_at(500, 300)], 0.0, 0.8)
    tracker.reset_countdown()
    landings = feed(tracker, [shuttle_at(500, 300)], 100.0, 2.0)

    assert landings[0][0] == pytest.approx(101.0)


def test_reset_countdown_keeps_a_landed_shuttle_from_scoring_again():
    tracker = StillShuttleTracker()

    feed(tracker, [shuttle_at(500, 300)], 0.0, 2.0)
    tracker.reset_countdown()
    landings = feed(tracker, [shuttle_at(500, 300)], 2.0, 5.0)

    assert landings == []
