"""Turning the model's raw output into shuttle boxes."""

import numpy as np
import pytest

from badminton_tracker.detector.detector import Detection, detections_from_arrays


def test_one_row_per_box():
    xyxy = np.array([[10.0, 20.0, 30.0, 40.0], [100.0, 110.0, 120.0, 130.0]])
    conf = np.array([0.9, 0.4])

    detections = detections_from_arrays(xyxy, conf)

    assert detections == [
        Detection(10.0, 20.0, 30.0, 40.0, pytest.approx(0.9)),
        Detection(100.0, 110.0, 120.0, 130.0, pytest.approx(0.4)),
    ]


def test_sorted_most_confident_first():
    xyxy = np.array([[0, 0, 5, 5], [10, 10, 15, 15], [20, 20, 25, 25]], dtype=float)
    conf = np.array([0.3, 0.8, 0.5])

    detections = detections_from_arrays(xyxy, conf)

    assert [d.confidence for d in detections] == pytest.approx([0.8, 0.5, 0.3])


def test_no_boxes_gives_empty_list():
    assert detections_from_arrays(np.zeros((0, 4)), np.zeros(0)) == []


def test_values_are_plain_python_floats():
    detection = detections_from_arrays(np.array([[1, 2, 3, 4]], dtype=np.float32), np.array([0.5]))[0]

    assert all(type(v) is float for v in detection)


def test_box_and_centre():
    detection = Detection(10.0, 20.0, 30.0, 60.0, 0.7)

    assert detection.box == (10.0, 20.0, 30.0, 60.0)
    assert detection.centre == (20.0, 40.0)
