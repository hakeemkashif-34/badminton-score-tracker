"""A shuttle that lands IN and slides out is still called IN.

Flat test view: 100 pixels = 1 metre. Times in seconds, 30 frames a second.
"""

import pytest

from badminton_tracker.court.geometry import compute_homography
from badminton_tracker.detector.detector import Detection
from referee_helpers import after_air
from badminton_tracker.referee.auto_referee import SLIDE_RADIUS_M, AutoReferee
from badminton_tracker.referee.rally import decide_rally, describe_call

FPS = 30
FLAT_CORNERS_PX = [(0, 0), (1340, 0), (1340, 518), (0, 518)]


def shuttle_at(x, y, confidence=0.9):
    return Detection(x - 5, y - 10, x + 5, y, confidence)


def feed(referee, detections, start, seconds):
    calls = []
    for i in range(round(seconds * FPS)):
        t = start + i / FPS
        call = referee.update(detections, t)
        if call is not None:
            calls.append((t, call))
    return calls


@pytest.fixture
def homography():
    return compute_homography(FLAT_CORNERS_PX)


@pytest.fixture
def referee(homography):
    return after_air(AutoReferee(homography))


def test_lands_in_and_slides_3_m_out_is_called_from_where_it_stopped(referee):
    # Touches down 0.4 m inside the back line, slides 20 px a frame to 3 m out.
    calls = []
    for i in range(19):
        x = 1300 + max(0, i - 1) * 20  # seen twice where it touched down, then slides
        call = referee.update([shuttle_at(x, 250)], i / FPS)
        assert call is None
    calls = feed(referee, [shuttle_at(1640, 250)], 19 / FPS, 1.5)

    assert len(calls) == 1
    call = calls[0][1]
    assert call.is_in is False
    assert call.winner.name == "B"
    assert call.distance_m == pytest.approx(2.95)  # nearest edge of the box
    assert call.contact_is_in is True  # still kept and printed, for information
    assert call.contact_distance_m == pytest.approx(0.4)


def test_contact_is_kept_when_the_slide_is_missed_for_under_1_second(referee):
    # Seen touching down IN, then missed for 0.6 s while it slides fast
    # (a blurry, fast shuttle), then seen lying 3 m out.
    feed(referee, [shuttle_at(1300, 250)], 0.0, 0.2)  # touchdown, then confirmed
    feed(referee, [], 0.2, 0.6)
    calls = feed(referee, [shuttle_at(1640, 250)], 0.8, 1.5)

    assert len(calls) == 1
    assert calls[0][1].contact_is_in is True
    assert referee.last_landing.contact == (1300, 250)


def test_contact_is_forgotten_when_the_shuttle_is_gone_over_1_second(referee):
    feed(referee, [shuttle_at(1300, 250)], 0.0, 0.1)
    feed(referee, [], 0.1, 1.2)
    calls = feed(referee, [shuttle_at(300, 250)], 1.3, 1.5)

    assert len(calls) == 1
    assert referee.last_landing.contact == (300, 250)


def test_slide_radius_is_5_m_by_default():
    assert SLIDE_RADIUS_M == 5.0


def test_confirmation_counts_sightings_up_to_5_m_away(referee):
    referee.update([shuttle_at(1000, 250)], 0.0)
    referee.update([shuttle_at(1000, 250)], 1 / FPS)  # touchdown
    referee.update([shuttle_at(1400, 250)], 2 / FPS)  # slid 4 m
    referee.update([shuttle_at(1400, 250)], 3 / FPS)

    assert referee.contact == (1000, 250)


def test_look_back_accepts_a_box_3_m_away_by_default(referee):
    earlier = [[shuttle_at(700, 250, 0.2)], [shuttle_at(700, 250, 0.2)]]

    for i in range(4):
        referee.update([shuttle_at(1000, 250)], i / FPS, lambda t: iter(earlier))

    assert referee.contact == (700, 250)


def test_slide_radius_can_be_set(homography):
    referee = after_air(AutoReferee(homography, slide_radius_m=2.0))
    earlier = [[shuttle_at(700, 250, 0.2)], [shuttle_at(700, 250, 0.2)]]  # 3 m away: too far

    for i in range(4):
        referee.update([shuttle_at(1000, 250)], i / FPS, lambda t: iter(earlier))

    assert referee.contact == (1000, 250)


def test_call_line_shows_stop_and_contact(homography):
    call = decide_rally(homography, (1290, 250), (1460, 250))

    assert describe_call(call) == (
        "Rally to Player B: OUT on Player B's half "
        "(stopped: OUT, 1.2 m outside; contact, for information: IN, 0.5 m inside)."
    )
