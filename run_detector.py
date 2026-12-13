"""The detector service. python run_game.py starts it, with the same options:

    python run_detector.py [--camera N | --video PATH] [--imgsz 960] [--conf 0.5] [--max-out 4] [--slide-radius 5] [--recalibrate]

Uses the saved court calibration, or asks you to click the 4 corners if
there isn't one. Prints one line per rally and publishes a landing event
for the game service to score.
"""

import argparse
import signal
import sys
import tkinter as tk

import redis

from badminton_tracker.court.calibration import load_calibration
from badminton_tracker.court.geometry import compute_homography
from badminton_tracker.monitoring.metrics import DETECTOR_METRICS_PORT, DetectorMetrics, serve_metrics
from badminton_tracker.detector.detector import MODEL_PATH, ShuttleDetector
from badminton_tracker.detector.person_detector import PERSON_MODEL, PersonDetector
from badminton_tracker.referee.person_filter import PERSON_EVERY_CHECKS
from badminton_tracker.referee.auto_referee import GAME_MIN_CONFIDENCE, MAX_OUTSIDE_COURT_M, SLIDE_RADIUS_M
from badminton_tracker.referee.file_names import calibration_file_for
from badminton_tracker.services.bus import NO_REDIS_MESSAGE, RedisBus
from badminton_tracker.services.detector_app import DetectorApp, calibrate, open_source
from badminton_tracker.services.events import KEYS, SCORES
from badminton_tracker.services.output import print_line_by_line

print_line_by_line()

DEFAULT_IMAGE_SIZE = 960


def main():
    parser = argparse.ArgumentParser(description="Detect landings from the camera or a video")
    source_group = parser.add_mutually_exclusive_group()
    source_group.add_argument("--camera", type=int, help="camera number, skips the picker")
    source_group.add_argument("--video", help="recorded video file to use instead of a camera")
    parser.add_argument("--imgsz", type=int, default=DEFAULT_IMAGE_SIZE,
                        help=f"detector image size (default {DEFAULT_IMAGE_SIZE})")
    parser.add_argument("--conf", type=float, default=GAME_MIN_CONFIDENCE,
                        help=f"lowest detector confidence to count a shuttle (default {GAME_MIN_CONFIDENCE})")
    parser.add_argument("--max-out", type=float, default=MAX_OUTSIDE_COURT_M,
                        help="ignore boxes more than this many court metres outside the court "
                             f"(default {MAX_OUTSIDE_COURT_M:g})")
    parser.add_argument("--slide-radius", type=float, default=SLIDE_RADIUS_M,
                        help="how far, in court metres, a shuttle can slide from where it "
                             f"first touched and still be the same landing (default {SLIDE_RADIUS_M:g})")
    parser.add_argument("--recalibrate", action="store_true", help="click the court corners again")
    args = parser.parse_args()

    try:
        bus = RedisBus([SCORES, KEYS])
    except redis.ConnectionError:
        sys.exit(NO_REDIS_MESSAGE)

    try:
        detector = ShuttleDetector(MODEL_PATH, args.imgsz, args.conf)
    except FileNotFoundError as error:
        sys.exit(str(error))

    # Tkinter first, before any OpenCV window, so they share one Mac app.
    root = tk.Tk()
    root.withdraw()

    source = open_source(args.camera, args.video)
    calibration_path = calibration_file_for(args.video)
    corners = None if args.recalibrate else load_calibration(calibration_path, source.frame_size)
    if corners is None:
        print(f"No calibration at {calibration_path}. Click the 4 singles court corners, then press Enter.")
        homography = calibrate(source, calibration_path)
        if homography is None:
            source.release()
            sys.exit("Not calibrated, so the game can't start.")
    else:
        print(f"Using saved calibration: {calibration_path}")
        homography = compute_homography(corners)

    print(f"Video: {source.name}. Model on {detector.device} at --imgsz {args.imgsz}.")
    print(f"Detector confidence threshold: {args.conf}")
    try:
        person_detector = PersonDetector()
        print(f"Person detector: {PERSON_MODEL} every {PERSON_EVERY_CHECKS} checks. "
              "Shuttles in a person's hands are ignored.")
    except Exception as error:  # e.g. no internet the first time, to download it
        print(f"No person detector ({error}). Shuttles in hands won't be ignored.")
        person_detector = None
    metrics = DetectorMetrics()
    serve_metrics(metrics.registry, DETECTOR_METRICS_PORT)  # for the dashboard
    app = DetectorApp(root, source, detector, homography, bus, video_path=args.video,
                      calibration_path=calibration_path, max_out_m=args.max_out,
                      slide_radius_m=args.slide_radius, person_detector=person_detector,
                      metrics=metrics)

    def stop(signum, frame):
        app.stop_requested = True  # quit at the next tick, so the recording is finished properly

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    app.run()


if __name__ == "__main__":
    main()
