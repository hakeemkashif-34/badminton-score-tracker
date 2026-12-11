"""Matching predicted boxes to labelled shuttles.

A prediction counts as finding a shuttle when it overlaps the labelled
box enough (IoU at least 0.5, the same rule mAP50 uses). Each labelled
shuttle can only be found once.
"""

import pytest

from badminton_tracker.detector.detector import Detection
from badminton_tracker.detector.matching import Counts, iou, match_frame

SHUTTLE = (100, 100, 120, 120)


def test_same_box_has_iou_1():
    assert iou(SHUTTLE, SHUTTLE) == pytest.approx(1.0)


def test_boxes_that_do_not_touch_have_iou_0():
    assert iou(SHUTTLE, (200, 200, 220, 220)) == 0.0


def test_half_overlap():
    # 20x20 boxes sharing a 10x20 strip: 200 / (400 + 400 - 200) = 1/3
    assert iou(SHUTTLE, (110, 100, 130, 120)) == pytest.approx(1 / 3)


def test_box_with_no_area_has_iou_0():
    assert iou((100, 100, 100, 100), (100, 100, 100, 100)) == 0.0


def test_good_prediction_finds_the_shuttle():
    counts = match_frame([Detection(101, 101, 121, 121, 0.9)], [SHUTTLE])

    assert counts == Counts(found=1, missed=0, false_alarms=0)


def test_no_prediction_misses_the_shuttle():
    assert match_frame([], [SHUTTLE]) == Counts(found=0, missed=1, false_alarms=0)


def test_prediction_on_an_empty_frame_is_a_false_alarm():
    counts = match_frame([Detection(500, 500, 520, 520, 0.8)], [])

    assert counts == Counts(found=0, missed=0, false_alarms=1)


def test_prediction_in_the_wrong_place_is_a_miss_and_a_false_alarm():
    counts = match_frame([Detection(500, 500, 520, 520, 0.8)], [SHUTTLE])

    assert counts == Counts(found=0, missed=1, false_alarms=1)


def test_two_predictions_on_one_shuttle_count_once():
    predictions = [Detection(100, 100, 120, 120, 0.9), Detection(102, 101, 121, 121, 0.6)]

    assert match_frame(predictions, [SHUTTLE]) == Counts(found=1, missed=0, false_alarms=1)


def test_two_shuttles_both_found():
    other = (300, 300, 320, 320)
    predictions = [Detection(300, 300, 320, 320, 0.7), Detection(100, 100, 120, 120, 0.9)]

    assert match_frame(predictions, [SHUTTLE, other]) == Counts(found=2, missed=0, false_alarms=0)


def test_higher_confidence_prediction_is_matched_first():
    # Both overlap the shuttle. The confident one should take it, not the weak one.
    weak = Detection(105, 100, 125, 120, 0.3)
    strong = Detection(100, 100, 120, 120, 0.9)

    counts = match_frame([weak, strong], [SHUTTLE])

    assert counts == Counts(found=1, missed=0, false_alarms=1)


def test_overlap_below_the_threshold_is_not_a_find():
    counts = match_frame([Detection(110, 100, 130, 120, 0.9)], [SHUTTLE], iou_threshold=0.5)

    assert counts == Counts(found=0, missed=1, false_alarms=1)


def test_lower_threshold_accepts_a_looser_box():
    counts = match_frame([Detection(110, 100, 130, 120, 0.9)], [SHUTTLE], iou_threshold=0.3)

    assert counts == Counts(found=1, missed=0, false_alarms=0)


def test_empty_frame_with_no_predictions_counts_nothing():
    assert match_frame([], []) == Counts(found=0, missed=0, false_alarms=0)
