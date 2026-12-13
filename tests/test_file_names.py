"""Names for call pictures, game recordings and their calibration files."""

from datetime import datetime
from pathlib import Path

from badminton_tracker.referee.file_names import (
    calibration_file_for,
    call_picture_path,
    recording_paths,
)

WHEN = datetime(2026, 12, 13, 18, 5, 9)


def test_call_picture_goes_in_recordings_calls():
    assert call_picture_path(WHEN) == Path("recordings/calls/2026-12-13_18-05-09.jpg")


def test_live_recording_and_its_calibration_share_a_name():
    video, calibration = recording_paths(WHEN)

    assert video == Path("recordings/2026-12-13_18-05-09.mp4")
    assert calibration == Path("recordings/2026-12-13_18-05-09.calibration.json")


def test_replaying_a_recording_finds_its_calibration():
    video, calibration = recording_paths(WHEN)

    assert calibration_file_for(str(video)) == calibration


def test_live_camera_uses_the_saved_camera_calibration():
    assert calibration_file_for(None) == Path("calibration/camera.json")
