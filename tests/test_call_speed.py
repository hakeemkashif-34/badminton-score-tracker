"""OUT shuttles on a small taped court, and faster calls.

Flat test view: 100 pixels = 1 metre. Times in seconds, 30 frames a second.
"""

import pytest

from badminton_tracker.court.geometry import compute_homography
from badminton_tracker.detector.detector import Detection
from referee_helpers import after_air
from badminton_tracker.referee.auto_referee import (
    MAX_OUTSIDE_COURT_M,
    AutoReferee,
    Throttle,
    describe_timings,
    ignored_message,
)
from badminton_tracker.referee.still_tracker import StillShuttleTracker

FPS = 30
FLAT_CORNERS_PX = [(0, 0), (1340, 0), (1340, 518), (0, 518)]


def shuttle_at(x, y, size=10):
    """A box whose bottom-centre (floor point) is at (x, y)."""
    return Detection(x - size / 2, y - size, x + size / 2, y, 0.9)


def feed(referee, detections, start, seconds):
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


# 1. The off-court limit

def test_default_limit_is_4_m():
    assert MAX_OUTSIDE_COURT_M == 4.0


def test_shuttle_3_5_m_outside_is_kept_and_called_out(referee):
    calls = feed(referee, [shuttle_at(1340 + 350, 250)], 0.0, 1.5)

    assert len(calls) == 1
    assert calls[0][1].is_in is False


def test_box_5_m_outside_is_ignored(referee):
    couch = shuttle_at(1340 + 500, 250)

    kept, ignored_m = referee.split_by_court([couch])

    assert kept == []
    assert ignored_m == pytest.approx(5.0)
    assert feed(referee, [couch], 0.0, 2.0) == []


def test_limit_can_be_set():
    referee = after_air(AutoReferee(compute_homography(FLAT_CORNERS_PX), max_out_m=2.0))

    kept, ignored_m = referee.split_by_court([shuttle_at(1340 + 300, 250)])

    assert kept == []
    assert ignored_m == pytest.approx(3.0)


def test_nothing_ignored_gives_no_distance(referee):
    shuttle = shuttle_at(1000, 250)

    assert referee.split_by_court([shuttle]) == ([shuttle], None)


def test_ignored_message():
    assert ignored_message(5.23, 4.0) == "Ignored: shuttle 5.2 m outside (limit 4 m)"
    assert ignored_message(3.0, 2.5) == "Ignored: shuttle 3.0 m outside (limit 2.5 m)"


def test_ignored_message_at_most_once_per_second():
    throttle = Throttle()

    assert throttle.ready(10.0)
    assert not throttle.ready(10.5)
    assert throttle.ready(11.0)
    assert not throttle.ready(11.9)


# 2. Faster calls

def test_still_second_counts_from_when_it_stopped_not_from_confirmation(referee):
    # A bounce is seen 6 m away first, then the shuttle lies still from frame 1.
    # The bounce is never confirmed, but the 1 second still keeps counting.
    referee.update([shuttle_at(400, 250)], 0.0)
    calls = feed(referee, [shuttle_at(1000, 250)], 1 / FPS, 2.0)

    assert len(calls) == 1
    assert calls[0][0] == pytest.approx(1 / FPS + 1.0)
    assert referee.last_landing.stopped_at == pytest.approx(1 / FPS)
    assert referee.last_landing.contact == (1000, 250)


def test_landing_waits_for_the_contact_to_be_confirmed(referee):
    # A slow detector: a bounce touches down 6 m away (seen at 0 and 0.2),
    # then the shuttle lies still from 0.4. The bounce is forgotten at 2.0,
    # the new contact at 2.4 is confirmed at 3.2, and only then is the call made.
    referee.update([shuttle_at(400, 250)], 0.0)
    referee.update([shuttle_at(400, 250)], 0.2)
    calls = []
    for i in range(1, 10):
        t = round(i * 0.4, 1)
        if referee.update([shuttle_at(1000, 250)], t) is not None:
            calls.append(t)

    assert calls == [3.2]
    assert referee.last_landing.stopped_at == pytest.approx(0.4)


def test_big_box_that_wobbles_still_counts_as_still():
    tracker = StillShuttleTracker()
    landings = []
    for i in range(round(1.5 * FPS)):
        wobble = 25 if i % 2 else 0  # more than 15 px, but small for an 80 px box
        landing = tracker.update([shuttle_at(500 + wobble, 300, size=80)], i / FPS)
        if landing is not None:
            landings.append(i / FPS)

    assert landings == [pytest.approx(1.0)]


def test_small_box_moving_25_px_is_still_moving():
    tracker = StillShuttleTracker()
    for i in range(round(1.5 * FPS)):
        wobble = 25 if i % 2 else 0
        assert tracker.update([shuttle_at(500 + wobble, 300, size=10)], i / FPS) is None


def test_timings_line():
    assert describe_timings(1.03, 0.31, 1.42) == \
        "Times: still 1.0 s, look-back 0.3 s, stop to call 1.4 s"
