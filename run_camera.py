"""Start the camera: python run_camera.py [--camera N | --video PATH] [--recalibrate]

With no options, shows each camera it finds and you press the number of
the iPhone.
"""

import argparse
import sys
from pathlib import Path

from badminton_tracker.camera.app import run
from badminton_tracker.camera.camera_picker import pick_camera
from badminton_tracker.camera.video_source import VideoSource, find_cameras

CAMERA_CALIBRATION_FILE = Path("calibration/camera.json")


def calibration_file_for_video(video_path):
    """match.mp4 -> match.calibration.json, next to the video."""
    video_path = Path(video_path)
    return video_path.with_name(video_path.stem + ".calibration.json")


def main():
    parser = argparse.ArgumentParser(description="iPhone video and court mapping")
    source_group = parser.add_mutually_exclusive_group()
    source_group.add_argument("--camera", type=int, help="camera number, skips the picker")
    source_group.add_argument("--video", help="recorded video file to use instead of a camera")
    parser.add_argument("--recalibrate", action="store_true", help="click the court corners again")
    args = parser.parse_args()

    if args.video:
        source = VideoSource.from_file(args.video)
        calibration_path = calibration_file_for_video(args.video)
    else:
        index = args.camera
        if index is None:
            cameras = find_cameras()
            if not cameras:
                sys.exit(
                    "No cameras found. On a Mac, check that your terminal has Camera "
                    "access in System Settings, Privacy and Security."
                )
            index = pick_camera(cameras)
            if index is None:
                return
        source = VideoSource.from_camera(index)
        calibration_path = CAMERA_CALIBRATION_FILE

    width, height = source.frame_size
    print(f"Video: {source.name}, {width}x{height} at {source.fps:.0f} fps")
    run(source, calibration_path, recalibrate=args.recalibrate)


if __name__ == "__main__":
    main()
