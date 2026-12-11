"""Watch the shuttle model live: python run_detect.py [--camera N | --video PATH]

Draws a box with its confidence around every shuttle it finds.
Q or Esc to quit.
"""

import argparse
import sys
import time

import cv2

from badminton_tracker.camera.camera_picker import pick_camera
from badminton_tracker.camera.display import GREEN, fit_to_window, label, status_bar, to_screen
from badminton_tracker.camera.video_source import VideoSource, find_cameras
from badminton_tracker.detector.detector import IMAGE_SIZE, MIN_CONFIDENCE, MODEL_PATH, ShuttleDetector

WINDOW = "Shuttle detector"


def open_source(args):
    if args.video:
        return VideoSource.from_file(args.video)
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
            sys.exit()
    return VideoSource.from_camera(index)


def draw(image, detections, scale):
    for d in detections:
        top_left = to_screen((d.x1, d.y1), scale)
        bottom_right = to_screen((d.x2, d.y2), scale)
        cv2.rectangle(image, top_left, bottom_right, GREEN, 2)
        label(image, f"shuttle {d.confidence:.2f}", (top_left[0], max(0, top_left[1] - 30)),
              size=0.5, colour=GREEN)


def main():
    parser = argparse.ArgumentParser(description="Run the shuttle model on live video")
    source_group = parser.add_mutually_exclusive_group()
    source_group.add_argument("--camera", type=int, help="camera number, skips the picker")
    source_group.add_argument("--video", help="recorded video file to use instead of a camera")
    parser.add_argument("--imgsz", type=int, default=IMAGE_SIZE, help=f"image size (default {IMAGE_SIZE})")
    parser.add_argument("--conf", type=float, default=MIN_CONFIDENCE,
                        help=f"lowest confidence to show (default {MIN_CONFIDENCE})")
    args = parser.parse_args()

    try:
        detector = ShuttleDetector(MODEL_PATH, args.imgsz, args.conf)
    except FileNotFoundError as error:
        sys.exit(str(error))
    source = open_source(args)
    print(f"Video: {source.name}. Model on {detector.device}. Q to quit.")

    try:
        while True:
            frame = source.read()
            if frame is None:
                print(f"{source.name} stopped giving pictures.")
                break
            start = time.monotonic()
            detections = detector.detect(frame)
            fps = 1 / max(time.monotonic() - start, 1e-6)

            image, scale = fit_to_window(frame)
            draw(image, detections, scale)
            width, height = source.frame_size
            status_bar(
                image,
                f"{width}x{height}  {source.name}   {len(detections)} shuttles   "
                f"model {fps:.0f} fps on {detector.device}   |   Q quit",
                recording=False,
            )
            cv2.imshow(WINDOW, image)
            key = cv2.waitKey(1) & 0xFF
            if key in (27, ord("q")):
                break
            if cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                break
    finally:
        source.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
