"""Turning a dragged box into a YOLO label line, and back.

YOLO wants one line per box: class x_center y_center width height,
each divided by the image size so it is between 0 and 1.
"""

import pytest

from badminton_tracker.dataset.yolo_labels import (
    box_to_yolo,
    format_label_lines,
    is_too_small,
    read_labels,
    write_labels,
    yolo_to_box,
)

W, H = 1920, 1080


def test_box_centre_and_size_are_divided_by_image_size():
    xc, yc, w, h = box_to_yolo(900, 500, 1020, 560, W, H)

    assert xc == pytest.approx(960 / W)
    assert yc == pytest.approx(530 / H)
    assert w == pytest.approx(120 / W)
    assert h == pytest.approx(60 / H)


def test_dragging_up_and_left_gives_the_same_box():
    assert box_to_yolo(1020, 560, 900, 500, W, H) == pytest.approx(
        box_to_yolo(900, 500, 1020, 560, W, H)
    )


def test_box_past_the_edge_is_clipped_to_the_image():
    xc, yc, w, h = box_to_yolo(-50, -20, 50, 80, W, H)

    assert xc == pytest.approx(25 / W)
    assert yc == pytest.approx(40 / H)
    assert w == pytest.approx(50 / W)
    assert h == pytest.approx(80 / H)


def test_whole_image_box():
    assert box_to_yolo(0, 0, W, H, W, H) == pytest.approx((0.5, 0.5, 1.0, 1.0))


def test_yolo_to_box_is_the_reverse():
    box = box_to_yolo(900, 500, 1020, 560, W, H)

    assert yolo_to_box(box, W, H) == pytest.approx((900, 500, 1020, 560))


def test_click_without_drag_is_too_small():
    assert is_too_small((500, 500, 502, 501))


def test_normal_shuttle_box_is_not_too_small():
    assert not is_too_small((500, 500, 520, 515))


def test_label_line_format():
    text = format_label_lines([(0.5, 0.25, 0.01, 0.02)])

    assert text == "0 0.500000 0.250000 0.010000 0.020000\n"


def test_more_than_one_box_gives_one_line_each():
    text = format_label_lines([(0.1, 0.2, 0.03, 0.04), (0.5, 0.6, 0.07, 0.08)])

    assert text.splitlines() == [
        "0 0.100000 0.200000 0.030000 0.040000",
        "0 0.500000 0.600000 0.070000 0.080000",
    ]


def test_no_shuttle_gives_empty_text():
    assert format_label_lines([]) == ""


def test_write_then_read_gives_the_same_boxes(tmp_path):
    path = tmp_path / "labels" / "clip__f000015.txt"
    boxes_px = [(900, 500, 1020, 560), (100, 200, 130, 220)]

    write_labels(path, boxes_px, W, H)
    boxes = read_labels(path)

    assert len(boxes) == 2
    assert boxes[0] == pytest.approx(box_to_yolo(*boxes_px[0], W, H), abs=1e-6)
    assert boxes[1] == pytest.approx(box_to_yolo(*boxes_px[1], W, H), abs=1e-6)


def test_no_shuttle_writes_an_empty_file(tmp_path):
    path = tmp_path / "clip__f000015.txt"

    write_labels(path, [], W, H)

    assert path.exists()
    assert path.read_text() == ""
    assert read_labels(path) == []


def test_reading_a_missing_file_gives_empty_list(tmp_path):
    assert read_labels(tmp_path / "nothing.txt") == []
