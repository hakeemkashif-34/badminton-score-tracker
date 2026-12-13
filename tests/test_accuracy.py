"""Accuracy fixes: ignore boxes far off the court, look back for the real
contact point, and don't trust a 1-frame detection.

Flat test view: 100 pixels = 1 metre. Times in seconds, 30 frames a second.
"""

import pytest

from badminton_tracker.court.geometry import compute_homography
from badminton_tracker.detector.detector import Detection
from referee_helpers import after_air
from badminton_tracker.referee.auto_referee import AutoReferee
from badminton_tracker.referee.frame_history import FrameHistory

FPS = 30
FLAT_CORNERS_PX = [(0, 0), (1340, 0), (1340, 518), (0, 518)]


def shuttle_at(x, y, confidence=0.9):
    """A box whose bottom-centre (floor point) is at (x, y)."""
    return Detection(x - 5, y - 10, x + 5, y, confidence)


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


# 1. Boxes far outside the court

def test_box_2_m_outside_the_court_is_ignored_with_a_1_m_limit():
    referee = after_air(AutoReferee(compute_homography(FLAT_CORNERS_PX), max_out_m=1.0))
    couch = shuttle_at(1340 + 200, 250)  # 2 m past the back line

    calls = feed(referee, [couch], 0.0, 3.0)

    assert calls == []
    assert referee.contact is None
    assert referee.seconds_left is None
    assert referee.near_court([couch]) == []


def test_box_half_a_metre_outside_the_court_is_kept(referee):
    shuttle = shuttle_at(1340 + 50, 250)  # 0.5 m past the back line

    calls = feed(referee, [shuttle], 0.0, 1.5)

    assert len(calls) == 1
    assert calls[0][1].is_in is False
    assert referee.near_court([shuttle]) == [shuttle]


# 2. Look back for the real contact point

def test_look_back_finds_an_earlier_contact_point(referee):
    # Newest to oldest: the frames just before the first detection.
    earlier = [
        [shuttle_at(990, 250, 0.15)],
        [shuttle_at(980, 250, 0.12)],
        [],  # still in the air
    ]
    asked = []

    def earlier_detections(time):
        asked.append(time)
        return iter(earlier)

    for i in range(4):  # touches down on the 2nd sighting, confirmed on the 4th
        referee.update([shuttle_at(1000, 250)], 1.0 + i / FPS, earlier_detections)

    # 980 can't pass the touchdown test: the frame before it has no shuttle.
    assert referee.contact == (990, 250)
    assert asked == [1.0 + 1 / FPS]  # once per landing


def test_look_back_ignores_a_box_outside_a_1_m_slide_radius():
    referee = after_air(AutoReferee(compute_homography(FLAT_CORNERS_PX), slide_radius_m=1.0))
    earlier = [[shuttle_at(850, 250, 0.3)], [shuttle_at(850, 250, 0.3)]]  # 1.5 m away

    for i in range(4):
        referee.update([shuttle_at(1000, 250)], 1.0 + i / FPS, lambda time: iter(earlier))

    assert referee.contact == (1000, 250)


def test_frame_history_keeps_the_last_half_second_newest_first():
    history = FrameHistory()
    for i in range(21):  # frame 20 is the one being checked now
        history.add(i / FPS, f"frame {i}")

    before = history.before(20 / FPS)

    assert before[0] == "frame 19"
    assert before[-1] == "frame 5"
    assert len(before) == 15


# 3. Don't trust a 1-frame detection

def test_single_frame_detection_is_not_saved(referee):
    referee.update([shuttle_at(1000, 250)], 0.0)
    for i in range(1, 6):
        referee.update([], i / FPS)

    assert referee.contact is None


def test_detection_seen_in_only_1_of_the_next_5_frames_is_not_saved(referee):
    referee.update([shuttle_at(1000, 250)], 0.0)
    referee.update([shuttle_at(1000, 250)], 1 / FPS)
    for i in range(2, 6):
        referee.update([], i / FPS)

    assert referee.contact is None


def test_detection_seen_in_2_of_the_next_5_frames_is_saved(referee):
    referee.update([shuttle_at(1000, 250)], 0.0)
    referee.update([shuttle_at(1000, 250)], 1 / FPS)  # touchdown
    referee.update([], 2 / FPS)
    referee.update([shuttle_at(1003, 252)], 3 / FPS)
    referee.update([shuttle_at(1003, 252)], 4 / FPS)

    assert referee.contact == (1000, 250)


def test_after_a_forgotten_detection_the_next_one_starts_fresh(referee):
    referee.update([shuttle_at(1000, 250)], 0.0)
    for i in range(1, 6):
        referee.update([], i / FPS)

    calls = feed(referee, [shuttle_at(300, 250)], 1.0, 1.5)

    assert len(calls) == 1
    assert referee.contact == (300, 250)
    assert calls[0][1].winner.name == "B"
