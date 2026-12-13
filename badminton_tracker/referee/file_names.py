"""Where run_game.py saves and finds its files.

    call pictures       recordings/calls/2026-12-13_18-05-09.jpg
    live recording      recordings/2026-12-13_18-05-09.mp4
    its calibration     recordings/2026-12-13_18-05-09.calibration.json
"""

from pathlib import Path

RECORDINGS_FOLDER = Path("recordings")
CALLS_FOLDER = RECORDINGS_FOLDER / "calls"
CAMERA_CALIBRATION_FILE = Path("calibration/camera.json")
TIME_FORMAT = "%Y-%m-%d_%H-%M-%S"  # the same names run_camera.py's R key gives


def call_picture_path(when):
    return CALLS_FOLDER / f"{when:{TIME_FORMAT}}.jpg"


def recording_paths(when):
    """(video, calibration) for a live game started at this time."""
    video = RECORDINGS_FOLDER / f"{when:{TIME_FORMAT}}.mp4"
    return video, calibration_file_for(str(video))


def calibration_file_for(video_path):
    """The camera uses calibration/camera.json. A video uses its own file,
    match.mp4 -> match.calibration.json, the same as run_camera.py."""
    if not video_path:
        return CAMERA_CALIBRATION_FILE
    video_path = Path(video_path)
    return video_path.with_name(video_path.stem + ".calibration.json")
