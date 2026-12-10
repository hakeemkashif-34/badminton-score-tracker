"""Saving the 4 clicked corners so calibration isn't redone every run."""

import json

from badminton_tracker.court.calibration import load_calibration, save_calibration

CORNERS = [(412.5, 300.0), (1510.0, 305.0), (1830.0, 940.0), (95.0, 930.0)]
FRAME_SIZE = (1920, 1080)


def test_save_then_load_gives_the_same_corners(tmp_path):
    path = tmp_path / "camera.json"

    save_calibration(path, CORNERS, FRAME_SIZE)

    assert load_calibration(path, FRAME_SIZE) == CORNERS


def test_save_creates_the_folder(tmp_path):
    path = tmp_path / "calibration" / "camera.json"

    save_calibration(path, CORNERS, FRAME_SIZE)

    assert path.exists()


def test_saved_file_is_readable_json(tmp_path):
    path = tmp_path / "camera.json"

    save_calibration(path, CORNERS, FRAME_SIZE)
    data = json.loads(path.read_text())

    assert data["frame_size"] == [1920, 1080]
    assert data["corners_px"] == [list(c) for c in CORNERS]


def test_missing_file_gives_none(tmp_path):
    assert load_calibration(tmp_path / "nothing.json", FRAME_SIZE) is None


def test_different_video_size_gives_none(tmp_path):
    path = tmp_path / "camera.json"
    save_calibration(path, CORNERS, FRAME_SIZE)

    assert load_calibration(path, (3840, 2160)) is None


def test_broken_file_gives_none(tmp_path):
    path = tmp_path / "camera.json"
    path.write_text("not json")

    assert load_calibration(path, FRAME_SIZE) is None


def test_wrong_number_of_corners_gives_none(tmp_path):
    path = tmp_path / "camera.json"
    path.write_text(json.dumps({"frame_size": [1920, 1080], "corners_px": [[1, 2]]}))

    assert load_calibration(path, FRAME_SIZE) is None
