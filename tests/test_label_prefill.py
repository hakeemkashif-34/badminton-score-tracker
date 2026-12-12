"""run_label.py starts each unlabelled photo with the model's boxes."""

import cv2
import numpy as np

from badminton_tracker.dataset.label_screen import (
    BACKSPACE_KEYS,
    ENTER_KEYS,
    LabelScreen,
    next_screen,
    prefill_boxes,
    save,
)
from badminton_tracker.dataset.yolo_labels import read_labels
from badminton_tracker.detector.detector import Detection

ENTER = ENTER_KEYS[0]
BACKSPACE = BACKSPACE_KEYS[0]


def blank_frame():
    return np.zeros((100, 200, 3), np.uint8)


def test_model_boxes_become_boxes():
    detections = [Detection(10, 20, 30, 40, 0.9), Detection(50, 60, 70, 80, 0.4)]

    assert prefill_boxes(detections) == [(10, 20, 30, 40), (50, 60, 70, 80)]


def test_model_finding_nothing_gives_no_boxes():
    assert prefill_boxes([]) == []


def test_tiny_model_box_is_left_out():
    assert prefill_boxes([Detection(10, 20, 12, 40, 0.9)]) == []


def test_return_accepts_the_model_boxes(tmp_path):
    screen = LabelScreen(tmp_path / "a.jpg", blank_frame(), boxes=[(10, 20, 30, 40)])

    assert screen.on_key(ENTER) == "save"
    save(screen, tmp_path / "labels")

    assert len(read_labels(tmp_path / "labels" / "a.txt")) == 1


def test_backspace_removes_a_model_box():
    screen = LabelScreen("a.jpg", blank_frame(), boxes=[(10, 20, 30, 40), (50, 60, 70, 80)])

    screen.on_key(BACKSPACE)

    assert screen.boxes == [(10, 20, 30, 40)]


def test_dragging_adds_to_the_model_boxes():
    screen = LabelScreen("a.jpg", blank_frame(), boxes=[(10, 20, 30, 40)])

    screen.on_mouse(cv2.EVENT_LBUTTONDOWN, 100, 10, 0, None)
    screen.on_mouse(cv2.EVENT_LBUTTONUP, 120, 30, 0, None)

    assert screen.boxes == [(10, 20, 30, 40), (100, 10, 120, 30)]


def test_no_boxes_then_n_saves_no_shuttle():
    screen = LabelScreen("a.jpg", blank_frame(), boxes=[])

    assert screen.on_key(ENTER) is None  # nothing to accept
    assert screen.on_key(ord("n")) == "no_shuttle"


def test_already_labelled_photos_are_unchanged(tmp_path):
    images = tmp_path / "images"
    labels = tmp_path / "labels"
    images.mkdir()
    labels.mkdir()
    for name in ["a.jpg", "b.jpg"]:
        cv2.imwrite(str(images / name), blank_frame())
    (labels / "a.txt").write_text("0 0.5 0.5 0.1 0.1\n")
    seen = []

    def detect(frame):
        seen.append(frame.shape)
        return [Detection(10, 20, 30, 40, 0.9)]

    screen = next_screen(sorted(images.glob("*.jpg")), labels, set(), detect)

    assert screen.image_path.name == "b.jpg"
    assert screen.boxes == [(10, 20, 30, 40)]
    assert len(seen) == 1  # the model only ran on the unlabelled photo
    assert (labels / "a.txt").read_text() == "0 0.5 0.5 0.1 0.1\n"
