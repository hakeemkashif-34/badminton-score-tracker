"""Adding up found / missed / false alarms over all val frames, and
saying it in plain words."""

import pytest

from badminton_tracker.detector.matching import Counts, describe, precision, recall


def test_counts_add_up_over_frames():
    frames = [Counts(1, 0, 0), Counts(0, 1, 1), Counts(2, 0, 3)]

    assert sum(frames, Counts()) == Counts(found=3, missed=1, false_alarms=4)


def test_shuttles_in_labels_is_found_plus_missed():
    assert Counts(found=7, missed=3, false_alarms=2).shuttles == 10


def test_precision_is_found_out_of_all_boxes_drawn():
    assert precision(Counts(found=6, missed=0, false_alarms=2)) == pytest.approx(0.75)


def test_recall_is_found_out_of_all_shuttles():
    assert recall(Counts(found=6, missed=4, false_alarms=0)) == pytest.approx(0.6)


def test_no_boxes_drawn_gives_precision_0():
    assert precision(Counts(found=0, missed=5, false_alarms=0)) == 0.0


def test_no_shuttles_in_labels_gives_recall_0():
    assert recall(Counts(found=0, missed=0, false_alarms=3)) == 0.0


def test_describe_says_found_missed_and_false_alarms():
    text = describe(Counts(found=8, missed=2, false_alarms=3))

    assert "Found 8 of 10 shuttles" in text
    assert "Missed 2" in text
    assert "3 boxes on something that wasn't a shuttle" in text


def test_describe_uses_singular_for_one():
    text = describe(Counts(found=1, missed=0, false_alarms=1))

    assert "Found 1 of 1 shuttle" in text
    assert "1 box on something that wasn't a shuttle" in text
