"""Score a real game: camera window plus scoreboard, in one loop.

macOS only lets the main thread draw windows, for both Tkinter and
OpenCV. So everything runs on the main thread: Tkinter's mainloop calls
tick() over and over, and each tick reads one frame, runs the detector,
updates the referee, shows the frame with cv2.imshow and checks keys
with cv2.waitKey(1). The voice is the 'say' command in its own process,
so speaking never holds up the video.

Tkinter is started before any OpenCV window opens, so both share
Tkinter's Mac application object.
"""

import sys
import time
from pathlib import Path

import cv2

from badminton_tracker.camera.calibration_screen import CalibrationScreen
from badminton_tracker.camera.camera_picker import pick_camera
from badminton_tracker.camera.display import GREEN, YELLOW, fit_to_window, label, status_bar, to_screen
from badminton_tracker.camera.video_source import VideoSource, find_cameras
from badminton_tracker.court.calibration import save_calibration
from badminton_tracker.referee.auto_referee import AutoReferee
from badminton_tracker.referee.rally import describe_call
from badminton_tracker.scoreboard.announcer import Announcer
from badminton_tracker.scoreboard.scoreboard_window import ScoreboardWindow

WINDOW = "Badminton game"
CALIBRATE_WINDOW = "Calibrate the court"
CAMERA_CALIBRATION_FILE = Path("calibration/camera.json")
# Small enough to sit beside the scoreboard on a MacBook Air screen.
VIDEO_WINDOW_SIZE = (720, 405)
KEYS_HELP = "A point A   B point B   U undo   N new game   Q quit"


def open_source(camera_index, video_path):
    """The video file, the given camera, or the camera picked on screen."""
    if video_path:
        return VideoSource.from_file(video_path)
    if camera_index is None:
        cameras = find_cameras()
        if not cameras:
            sys.exit(
                "No cameras found. On a Mac, check that your terminal has Camera "
                "access in System Settings, Privacy and Security."
            )
        camera_index = pick_camera(cameras)
        if camera_index is None:
            sys.exit()
    return VideoSource.from_camera(camera_index)


def calibration_file_for(video_path):
    """The camera uses calibration/camera.json. A video uses its own file,
    match.mp4 -> match.calibration.json, the same as run_camera.py."""
    if not video_path:
        return CAMERA_CALIBRATION_FILE
    video_path = Path(video_path)
    return video_path.with_name(video_path.stem + ".calibration.json")


def calibrate(source, calibration_path):
    """Click the 4 court corners and press Enter. The homography, or None on Q."""
    screen = CalibrationScreen()
    view = {"scale": 1.0}

    def on_mouse(event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN:
            screen.on_click(x / view["scale"], y / view["scale"])

    cv2.namedWindow(CALIBRATE_WINDOW, cv2.WINDOW_AUTOSIZE)
    cv2.setMouseCallback(CALIBRATE_WINDOW, on_mouse)
    try:
        while True:
            frame = source.read()
            if frame is None:
                return None
            image, view["scale"] = fit_to_window(frame)
            screen.render(image, view["scale"])
            status_bar(image, f"{screen.keys_help}   Q quit", recording=False)
            cv2.imshow(CALIBRATE_WINDOW, image)

            key = cv2.waitKey(1) & 0xFF
            if cv2.getWindowProperty(CALIBRATE_WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                return None
            if key in (27, ord("q")):
                return None
            homography = screen.on_key(key)
            if homography is not None:
                save_calibration(calibration_path, screen.corners, source.frame_size)
                print(f"Saved calibration: {calibration_path}")
                return homography
    finally:
        cv2.destroyWindow(CALIBRATE_WINDOW)


class GameApp:
    def __init__(self, root, source, detector, homography):
        self.root = root
        self.source = source
        self.detector = detector
        self.referee = AutoReferee(homography)
        self.frames_read = 0
        self.running = True

        self.scoreboard = ScoreboardWindow(root, Announcer(), fullscreen=False)
        # Replace the scoreboard's own key handler so Q quits here too.
        root.bind("<Key>", lambda event: self.handle_key(event.keysym.lower()))
        root.protocol("WM_DELETE_WINDOW", self.quit)

        cv2.namedWindow(WINDOW, cv2.WINDOW_AUTOSIZE)
        cv2.moveWindow(WINDOW, 0, 0)

    def run(self):
        print("Press A or B to choose who serves first. " + KEYS_HELP)
        self.root.deiconify()
        self.root.after(1, self.tick)
        try:
            self.root.mainloop()
        finally:
            self.source.release()
            cv2.destroyAllWindows()

    def quit(self):
        if self.running:
            self.running = False
            self.root.destroy()

    def handle_key(self, key):
        if key in ("q", "escape"):
            self.quit()
        elif key in ("a", "b", "u", "n", "h"):
            self.scoreboard.handle_key(key)

    def frame_time(self):
        """Seconds. A video uses its own clock, so it scores the same
        whether the laptop keeps up with it or not."""
        if self.source.is_file:
            return self.frames_read / self.source.fps
        return time.monotonic()

    def tick(self):
        if not self.running:
            return
        frame = self.source.read()
        if frame is None:
            print(f"{self.source.name} stopped giving pictures.")
            self.quit()
            return
        self.frames_read += 1

        detections = self.detector.detect(frame)
        call = self.referee.update(detections, self.frame_time())
        if call is not None:
            self.on_rally(call)

        self.show(frame, detections)
        key = cv2.waitKey(1) & 0xFF
        if cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
            self.quit()
            return
        if key == 27:
            self.handle_key("escape")
        elif key != 255:
            self.handle_key(chr(key).lower())

        if self.running:
            self.root.after(1, self.tick)

    def on_rally(self, call):
        print(describe_call(call))
        game = self.scoreboard.game
        if game is None:
            print("  Not counted: press A or B to choose who serves first.")
        elif game.is_game_over:
            print("  Not counted: the game is over. Press N for a new game.")
        else:
            self.scoreboard.record_point(call.winner)

    def show(self, frame, detections):
        image, scale = fit_to_window(frame, VIDEO_WINDOW_SIZE)
        best = max(detections, key=lambda d: d.confidence, default=None)
        if best is not None:
            top_left = to_screen((best.x1, best.y1), scale)
            bottom_right = to_screen((best.x2, best.y2), scale)
            cv2.rectangle(image, top_left, bottom_right, GREEN, 2)

            seconds_left = self.referee.seconds_left
            if seconds_left is not None:
                label(image, f"{seconds_left:.1f}", (bottom_right[0] + 6, top_left[1] - 10),
                      size=0.8, colour=YELLOW, thickness=2)
        status_bar(image, f"{self.source.name}   |   {KEYS_HELP}", recording=False)
        cv2.imshow(WINDOW, image)
