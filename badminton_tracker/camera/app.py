"""The camera window: calibrate the court, then check it on live video.

Keys work on both screens:
    R      start or stop recording the raw video
    Space  pause or resume
    Q/Esc  quit
"""

import cv2

from badminton_tracker.camera.calibration_screen import CalibrationScreen
from badminton_tracker.camera.check_screen import CheckScreen
from badminton_tracker.camera.display import fit_to_window, status_bar
from badminton_tracker.camera.recorder import Recorder
from badminton_tracker.court.calibration import load_calibration, save_calibration
from badminton_tracker.court.geometry import compute_homography

WINDOW = "Badminton camera"


def run(source, calibration_path, recalibrate=False):
    corners = None if recalibrate else load_calibration(calibration_path, source.frame_size)
    if corners is None:
        screen = CalibrationScreen()
    else:
        print(f"Using saved calibration: {calibration_path}")
        screen = CheckScreen(compute_homography(corners))

    recorder = Recorder()
    view = {"screen": screen, "scale": 1.0}

    def on_mouse(event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN:
            scale = view["scale"]
            view["screen"].on_click(x / scale, y / scale)

    cv2.namedWindow(WINDOW, cv2.WINDOW_AUTOSIZE)
    cv2.setMouseCallback(WINDOW, on_mouse)

    frame = source.first_frame
    paused = False
    try:
        while True:
            if not paused:
                new_frame = source.read()
                if new_frame is None:
                    print(f"{source.name} stopped giving pictures.")
                    break
                frame = new_frame
                recorder.write(frame)

            screen = view["screen"]
            image, view["scale"] = fit_to_window(frame)
            screen.render(image, view["scale"])
            width, height = source.frame_size
            pause_text = "   PAUSED" if paused else ""
            status_bar(
                image,
                f"{width}x{height}  {source.name}{pause_text}   |   {screen.keys_help}"
                "   R record   Space pause   Q quit",
                recorder.is_recording,
            )
            cv2.imshow(WINDOW, image)

            key = cv2.waitKey(1) & 0xFF
            if cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                break
            if key == 255:
                continue
            if key in (27, ord("q")):
                break
            if key == ord("r"):
                recorder.toggle(source.fps, source.frame_size)
            elif key == ord(" "):
                paused = not paused
            elif key == ord("c") and isinstance(screen, CheckScreen):
                view["screen"] = CalibrationScreen()
            else:
                homography = screen.on_key(key)
                if homography is not None:
                    save_calibration(calibration_path, screen.corners, source.frame_size)
                    print(f"Saved calibration: {calibration_path}")
                    view["screen"] = CheckScreen(homography)
    finally:
        recorder.stop()
        source.release()
        cv2.destroyAllWindows()
