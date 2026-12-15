"""The detector service: camera, detection, calibration and landing rules.

When a landing is decided it publishes a landing event, and the game
service scores it. Score events tell it when to pause (before the coin
toss) and when a point was given by key (cooldown).

The camera window fills the left two thirds of the screen; the game
service's scoreboard has the rest. V hides the camera window while the
scoreboard is full screen, with detection still running, and back again.
Keys typed here are sent to the game service too, and the other way
round, so keys work in either window.

macOS only lets the main thread draw windows. So everything runs on the
main thread: Tkinter's mainloop calls tick() over and over, and each
tick reads waiting events, reads one frame, runs the detector, updates
the referee, shows the frame with cv2.imshow and checks keys with
cv2.waitKey(1). Tkinter stays hidden; it gives the screen size and the
main loop, and is started before any OpenCV window opens, so both share
Tkinter's Mac application object.
"""

import shutil
import sys
import time
from datetime import datetime

import cv2
import redis

from badminton_tracker.camera.calibration_screen import CalibrationScreen
from badminton_tracker.camera.camera_reader import CameraReader
from badminton_tracker.camera.camera_picker import pick_camera
from badminton_tracker.camera.mac_cameras import (
    NO_IPHONE_MESSAGE,
    camera_number_for,
    camera_unique_id,
    iphone_cameras,
    list_mac_cameras,
)
from badminton_tracker.camera.display import (
    FONT,
    Fit,
    GREEN,
    RED,
    WHITE,
    YELLOW,
    fit_for_window,
    fit_to_window,
    label,
    render_fit,
    screen_px,
    status_bar,
)
from badminton_tracker.camera.recorder import Recorder
from badminton_tracker.camera.video_source import VideoSource, find_cameras
from badminton_tracker.court.calibration import save_calibration
from badminton_tracker.court.geometry import COURT_CORNERS_M, COURT_WIDTH_M, NET_X_M, court_to_pixel, pixel_to_court
from badminton_tracker.referee.auto_referee import (
    MAX_OUTSIDE_COURT_M,
    NEVER_IN_AIR_MESSAGE,
    SLIDE_RADIUS_M,
    AutoReferee,
    Throttle,
    describe_timings,
    ignored_message,
)
from badminton_tracker.referee.file_names import call_picture_path, recording_paths
from badminton_tracker.referee.frame_history import FrameHistory
from badminton_tracker.referee.game_keys import SHARED_KEYS, lines_to_draw
from badminton_tracker.referee.person_filter import HANDS_MESSAGE, PersonSchedule, split_by_people
from badminton_tracker.referee.playback import PlaybackClock, detection_rate
from badminton_tracker.referee.rally import describe_call
from badminton_tracker.referee.reconnect import RECONNECTING_MESSAGE, Reconnector, camera_lost
from badminton_tracker.referee.screen_split import WindowPlace, screen_area, split_places
from badminton_tracker.referee.window_placer import PLACE_TIMES_MS, mac_place, placement_line
from badminton_tracker.referee.window_title import window_title
from badminton_tracker.services.bus import NO_REDIS_MESSAGE
from badminton_tracker.services.events import CAMERA_SHOWN, KEYS, SCORE_KEY, key_event, landing_event
from badminton_tracker.services.score_follower import ScoreFollower

CALIBRATE_WINDOW = "Calibrate the court"
# A Retina screen has 2 real pixels per point. The picture is made at the
# window's real pixel size, so macOS shows it without stretching it.
PIXELS_PER_POINT = 2
# Camera window text (OpenCV font scale), big enough to read from across the court.
TEXT_SIZE = 1.3
TEXT_THICKNESS = 3
# How thick the court lines look on screen, whatever the window size.
COURT_LINE_SCREEN_PX = 2.5
# Wait for macOS to finish leaving full screen before placing the windows.
LEAVE_FULL_SCREEN_MS = 700
TOSS_RESULT_SECONDS = 4
SENDER = "detector"
PAUSED_TICK_MS = 30
# How often the terminal shows the detector's speed.
RATE_PRINT_SECONDS = 5
# Text and lines on a call picture are sized as on a camera window this many points wide.
CALL_PICTURE_POINTS_WIDE = 960
PERSON_GREY = (110, 110, 110)  # faint, so it doesn't get in the way


def open_source(camera_index, video_path):
    """The video file, the given camera, or the camera picked on screen.
    A replay stops at the end of the video instead of starting over."""
    if video_path:
        return VideoSource.from_file(video_path, loop=False)
    if camera_index is None:
        camera_index = find_iphone_camera()
    return VideoSource.from_camera(camera_index)


def camera_reopener(camera_number):
    """A function that opens the same camera again, or returns None if it
    can't yet. On a Mac the camera is found by its unique ID, since its
    number can change when the iPhone comes back."""
    try:
        unique_id = camera_unique_id(list_mac_cameras(), camera_number)
    except ImportError:
        unique_id = None

    def reopen():
        number = camera_number
        if unique_id is not None:
            number = camera_number_for(list_mac_cameras(), unique_id)
            if number is None:
                return None
        try:
            return VideoSource.from_camera(number)
        except RuntimeError:
            return None

    return reopen


def find_iphone_camera():
    """The iPhone's camera number. Uses it straight away if there is one
    iPhone, shows the picker if there are several, stops if there is none."""
    try:
        iphones = iphone_cameras(list_mac_cameras())
    except ImportError:
        sys.exit("Can't read the Mac's camera names. Run: pip install -r requirements.txt")
    if not iphones:
        sys.exit(NO_IPHONE_MESSAGE)
    if len(iphones) == 1:
        number, name = iphones[0]
        print(f"Using {name} (camera {number}).")
        return number

    cameras = find_cameras(indices=[number for number, _ in iphones])
    if not cameras:
        sys.exit(
            "The iPhone camera gave no picture. Check that your terminal has Camera "
            "access in System Settings, Privacy and Security."
        )
    number = pick_camera(cameras)
    if number is None:
        sys.exit()
    return number



def calibrate(source, calibration_path):
    """Click the 4 court corners and press Enter. The homography, or None on Esc."""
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
            if frame is None and source.is_file:
                source.rewind()  # keep showing the video while the corners are clicked
                frame = source.read()
            if frame is None:
                return None
            image, view["scale"] = fit_to_window(frame)
            screen.render(image, view["scale"])
            status_bar(image, f"{screen.keys_help}   Esc quit", recording=False)
            cv2.imshow(CALIBRATE_WINDOW, image)

            key = cv2.waitKey(1) & 0xFF
            if cv2.getWindowProperty(CALIBRATE_WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                return None
            if key == 27:
                return None
            homography = screen.on_key(key)
            if homography is not None:
                save_calibration(calibration_path, screen.corners, source.frame_size)
                print(f"Saved calibration: {calibration_path}")
                return homography
    finally:
        cv2.destroyWindow(CALIBRATE_WINDOW)


class DetectorApp:
    def __init__(self, root, source, detector, homography, bus, video_path=None, calibration_path=None,
                 max_out_m=MAX_OUTSIDE_COURT_M, slide_radius_m=SLIDE_RADIUS_M,
                 person_detector=None, metrics=None):
        """bus is a RedisBus subscribed to the score and key channels.
        metrics is a DetectorMetrics for the dashboard, or None."""
        self.root = root
        self.metrics = metrics
        self.bus = bus
        self.window = window_title(video_path)  # the camera window's name and title
        self.source = source
        self.detector = detector
        self.referee = AutoReferee(homography, max_out_m, slide_radius_m)
        self.follower = ScoreFollower(self.referee)  # paused until the coin toss
        self.ignored_throttle = Throttle()  # "Ignored: ..." at most once a second
        self.never_in_air_throttle = Throttle()
        # People, found every few checks: shuttles in their hands are ignored.
        self.person_detector = person_detector
        self.person_schedule = PersonSchedule()
        self.people = []
        self.hands_throttle = Throttle()
        self.court_lines_shown = True  # L hides them
        self.look_back_seconds = 0.0
        self.court_lines_px = court_lines_in_pixels(homography)
        self.frames_read = 0
        self.playback = PlaybackClock(source.fps)  # keeps a video at its real speed
        self.detections = []
        self.rate_started = None
        self.rate_frames = 0
        self.recorder = Recorder()
        # Every frame from the last half second, for looking back at a landing.
        # A live camera is read on its own thread so no frame is lost.
        self.history = FrameHistory()
        self.reader = None
        self.reconnector = None  # set while the live camera is lost
        if not source.is_file:
            self.start_recording(calibration_path)
            self.reader = CameraReader(source)
            self.camera_size = source.frame_size
            self.reopen_camera = camera_reopener(source.camera_number)
        self.running = True
        self.stop_requested = False  # set by Ctrl+C or the launcher, checked each tick
        self.frame = source.first_frame
        self.toss_result = None  # (text, time shown) after a flip

        self.full_screen = False
        self.camera_shown = False
        self.camera_place, _ = self.split_places()
        self.window_size = (self.camera_place.width, self.camera_place.height)
        self.placing_started = False  # placed through macOS after the first frame
        # A game may already be going, if the game service started first.
        latest = bus.load(SCORE_KEY)
        if latest is not None:
            self.follow_score(latest)
        self.open_camera_window()

    def split_places(self):
        """Camera on the left two thirds, the game service's scoreboard on the rest, full height.

        The windows sit between the menu bar and the Dock, with the title
        bar counted in the height (see screen_split.py)."""
        return split_places(screen_area(self.root))

    def open_camera_window(self):
        # Drag the window to any size. The picture is padded with black to
        # the window's shape (see show), so it is never squashed.
        cv2.namedWindow(self.window, cv2.WINDOW_NORMAL | cv2.WINDOW_FREERATIO)
        cv2.resizeWindow(self.window, self.camera_place.width, self.camera_place.height)
        cv2.moveWindow(self.window, self.camera_place.x, self.camera_place.y)
        self.camera_shown = True

    def place_camera_window(self, first=False, report=False):
        """The left two thirds of the screen, full height, through macOS when it can.
        report: print where it is."""
        if self.full_screen or not self.running or not self.camera_shown:
            return
        area = screen_area(self.root)
        self.camera_place = split_places(area)[0]
        place = self.camera_place
        cv2.resizeWindow(self.window, place.width, place.height)
        cv2.moveWindow(self.window, place.x, place.y)
        got = mac_place(self.window, place, area, activate=first)
        how = "macOS"
        if got is None:  # not a Mac: OpenCV placed it
            got = WindowPlace(*cv2.getWindowImageRect(self.window))
            how = "OpenCV"
        if report:
            print(placement_line("Camera window", place, got, area, how))

    def run(self):
        self.root.after(1, self.tick)
        try:
            self.root.mainloop()
        finally:
            self.recorder.stop()
            if self.reader is not None:
                self.reader.release_when_stopped()
            else:
                self.source.release()
            cv2.destroyAllWindows()

    def quit(self):
        """Esc or closing the camera window: the game service stops too."""
        if self.running:
            self.running = False
            try:
                self.bus.publish(KEYS, key_event("escape", SENDER))
            except redis.ConnectionError:
                pass  # Redis is already gone
            self.root.destroy()

    @property
    def waiting_for_toss(self):
        return self.follower.waiting_for_toss

    def handle_key(self, key, from_other=False):
        """Esc, V and L are handled here. The other keys are the game service's."""
        if key in SHARED_KEYS and not from_other:
            self.bus.publish(KEYS, key_event(key, SENDER))
        if key == "escape":
            self.quit()
        elif key == "v":
            self.toggle_full_screen()
        elif key == "l":
            self.court_lines_shown = not self.court_lines_shown

    def read_events(self):
        """Score events and keys from the game service."""
        for _channel, event in self.bus.messages():
            if event["type"] == "score":
                self.follow_score(event)
            elif event["type"] == "key" and event["sender"] != SENDER:
                self.handle_key(event["key"], from_other=True)
            if not self.running:
                return

    def follow_score(self, event):
        toss = self.follower.on_score(event, self.frame_time())
        if toss is not None:
            self.toss_result = (toss, time.monotonic())
        elif self.waiting_for_toss:
            self.toss_result = None

    def toggle_full_screen(self):
        """V: camera window hidden while the scoreboard is full screen, or back to the split."""
        self.full_screen = not self.full_screen
        if self.full_screen:
            self.camera_shown = False
            cv2.destroyWindow(self.window)
            cv2.waitKey(1)  # let OpenCV close it
        else:
            self.root.after(LEAVE_FULL_SCREEN_MS, self.restore_split)

    def restore_split(self):
        if self.full_screen or self.camera_shown or not self.running:
            return
        self.camera_place, _ = self.split_places()
        self.open_camera_window()
        self.root.after(PLACE_TIMES_MS[0], lambda: self.place_camera_window(first=True))

    def frame_time(self):
        """Seconds. A video uses its own clock, so it scores the same
        whether the laptop keeps up with it or not."""
        if self.source.is_file:
            return self.frames_read / self.source.fps
        return time.monotonic()

    def tick(self):
        if not self.running:
            return
        if self.stop_requested:
            self.quit()
            return
        try:
            self.read_events()
        except redis.ConnectionError:
            print(NO_REDIS_MESSAGE)
            self.quit()
            return
        if not self.running:
            return
        if self.waiting_for_toss:
            # Paused: keep showing the last frame, detect and score nothing.
            self.playback.pause()
            if self.recorder.is_recording:
                self.record_clock.pause()
            self.rate_started = None
            self.detections = []
        elif self.source.is_file:
            if self.read_due_frames():
                self.check_frame(self.frame_time(), self.history.before)
        elif self.reconnector is not None:
            self.try_reconnect()
            if not self.running:
                return
        else:
            latest = self.reader.take_latest()
            if latest is not None:
                frame_time, frame = latest
                if (frame.shape[1], frame.shape[0]) != self.camera_size:
                    # Came back at another size: match the calibration and the recording.
                    frame = cv2.resize(frame, self.camera_size)
                self.frame = frame
                self.record(self.frame)
                self.check_frame(frame_time, self.reader.frames_before)
            elif camera_lost(self.reader.stopped, time.monotonic() - self.reader.last_frame_time):
                self.lose_camera()

        if self.camera_shown:
            # Hidden in full-screen mode; keys then come from the scoreboard, as key events.
            self.show(self.frame, self.detections)
            key = cv2.waitKey(1) & 0xFF
            if cv2.getWindowProperty(self.window, cv2.WND_PROP_VISIBLE) < 1:
                self.quit()
                return
            if key == 27:
                self.handle_key("escape")
            elif key != 255:
                self.handle_key(chr(key).lower())

        if self.running:
            self.root.after(PAUSED_TICK_MS if self.waiting_for_toss else 1, self.tick)

    def lose_camera(self):
        """Keep the score and the recording file, and start reconnecting."""
        print(RECONNECTING_MESSAGE)
        self.reader.release_when_stopped()
        self.detections = []
        self.referee.reset_countdown()
        self.reconnector = Reconnector(time.monotonic())

    def try_reconnect(self):
        """Every 2 seconds, try to reopen the same camera. Quit after 60 seconds."""
        self.record_clock.pause()  # the recording carries on from where it stopped
        now = time.monotonic()
        if self.reconnector.should_try(now):
            source = self.reopen_camera()
            if source is not None:
                print(f"Camera back: {source.name}. Recording to the same file.")
                self.source = source
                self.reader = CameraReader(source)
                self.reconnector = None
                return
        if self.reconnector.gave_up(now):
            print("Couldn't reconnect to the camera in 60 seconds.")
            self.quit()

    def read_due_frames(self):
        """Video only: read every frame that is due, keeping them all in the
        history. The newest is the one the detector checks. False if no
        frame is due yet."""
        count = self.playback.frames_to_take(time.monotonic(), self.frames_read)
        for _ in range(count):
            frame = self.source.read(wait=False)
            if frame is None:
                # The end of the replay: stop everything, the same as Esc.
                print(f"End of {self.source.name}. Stopping.")
                self.quit()
                return False
            self.frame = frame
            self.frames_read += 1
            self.history.add(self.frame_time(), self.frame)
        return count > 0

    def check_frame(self, frame_time, frames_before):
        """Detect, score, and look back for the contact point on a new landing."""
        if self.person_detector is not None and self.person_schedule.due():
            self.people = self.person_detector.detect(self.frame)
        found = self.detector.detect(self.frame)
        self.detections, ignored_m = self.referee.split_by_court(found)
        if ignored_m is not None and self.ignored_throttle.ready(time.monotonic()):
            print(ignored_message(ignored_m, self.referee.max_out_m))
        near_court = len(self.detections)
        self.detections, in_hands = split_by_people(self.detections, self.people)
        if in_hands and self.hands_throttle.ready(time.monotonic()):
            print(HANDS_MESSAGE)
        if self.metrics is not None:
            self.metrics.frame(found=len(self.detections), too_far_outside=len(found) - near_court,
                               in_hands=near_court - len(self.detections))
        self.count_detection()

        def look_back(t):
            self.look_back_seconds = 0.0
            return self.look_back_detections(frames_before(t))

        call = self.referee.update(self.detections, frame_time, look_back)
        if self.referee.never_in_air and self.never_in_air_throttle.ready(time.monotonic()):
            print(NEVER_IN_AIR_MESSAGE)
        if call is not None:
            self.on_rally(call)

    def look_back_detections(self, frames):
        """Detections for earlier frames, newest first. Each frame is only
        checked if the referee asks for it. Adds up the time it takes."""
        for frame in frames:
            started = time.monotonic()
            detections = split_by_people(self.detector.detect(frame), self.people)[0]
            self.look_back_seconds += time.monotonic() - started
            yield detections

    def clock_now(self):
        """Now, on the same clock as the frame times: the wall clock for a
        camera, the video time that should be playing for a video."""
        if not self.source.is_file:
            return time.monotonic()
        clock = self.playback
        if clock.last_now is None:
            return clock.seconds
        return clock.seconds + time.monotonic() - clock.last_now

    def count_detection(self):
        """Every few seconds, print how many frames per second the detector handles."""
        now = time.monotonic()
        if self.rate_started is None:
            self.rate_started, self.rate_frames = now, 0
            return
        self.rate_frames += 1
        seconds = now - self.rate_started
        if seconds >= RATE_PRINT_SECONDS:
            rate = detection_rate(self.rate_frames, seconds)
            if self.metrics is not None:
                self.metrics.frames_per_second(rate)
            line = f"Detector: {rate:.1f} frames per second"
            if self.source.is_file and rate < self.source.fps - 0.5:
                line += f" (the video is {self.source.fps:.0f}, so the rest are skipped)"
            print(line)
            self.rate_started, self.rate_frames = now, 0

    def start_recording(self, calibration_path):
        """Record a live game, and save its calibration next to it for replaying with --video."""
        video_path, recording_calibration = recording_paths(datetime.now())
        self.recorder.start(self.source.fps, self.source.frame_size, path=video_path)
        shutil.copyfile(calibration_path, recording_calibration)
        print(f"Saved calibration for the recording: {recording_calibration}")
        # Frames are written by the wall clock, so the recording plays at real speed
        # even when the detector is slower than the camera.
        self.record_clock = PlaybackClock(self.source.fps)
        self.frames_recorded = 0

    def record(self, frame):
        if not self.recorder.is_recording:
            return
        count = self.record_clock.frames_to_take(time.monotonic(), self.frames_recorded)
        for _ in range(count):
            self.recorder.write(frame)
        self.frames_recorded += count

    def save_call_picture(self, call):
        """The frame with the box, the red contact dot, a white dot where it
        stopped, court lines and the call written along the bottom."""
        path = call_picture_path(datetime.now())
        path.parent.mkdir(parents=True, exist_ok=True)
        image = self.frame.copy()
        height, width = image.shape[:2]
        fit = Fit((width, height), 1.0, (0, 0), width / CALL_PICTURE_POINTS_WIDE)
        self.draw_overlay(image, fit, self.detections)
        stopped = self.referee.last_landing.spot
        cv2.circle(image, fit.to_canvas(stopped), screen_px(4, fit), WHITE, cv2.FILLED, cv2.LINE_AA)
        ui = fit.ui_scale
        text = describe_call(call)
        size = TEXT_SIZE
        thickness = max(1, round(TEXT_THICKNESS * ui))
        text_w = cv2.getTextSize(text, FONT, size * ui, thickness)[0][0]
        room = width - round(40 * ui)
        if text_w > room:
            size *= room / text_w
        # Along the bottom, so it never hides a shuttle near the far line.
        (_, text_h), baseline = cv2.getTextSize(text, FONT, size * ui, thickness)
        banner_h = text_h + baseline + 2 * round(6 * ui)
        label(image, text, (round(10 * ui), height - banner_h - round(10 * ui)), size=size,
              colour=YELLOW, thickness=TEXT_THICKNESS, ui_scale=ui)
        cv2.imwrite(str(path), image)
        return path

    def on_rally(self, call):
        picture = self.save_call_picture(call)
        print(f"{describe_call(call)} Saved {picture}")
        landing = self.referee.last_landing
        stop_to_call_s = self.clock_now() - landing.stopped_at
        print("  " + describe_timings(landing.time - landing.stopped_at, self.look_back_seconds, stop_to_call_s))
        # Where it stopped, in court metres, is only for the match history and report.
        spot_m = pixel_to_court(self.referee.homography, landing.spot)
        self.bus.add_landing(landing_event(call, landing.time, stop_to_call_s, spot_m))

    def current_window_size(self):
        """The camera window's picture area in points, after any dragging."""
        try:
            _, _, width, height = cv2.getWindowImageRect(self.window)
        except cv2.error:
            return self.window_size
        if width < 50 or height < 50:
            return self.window_size
        return (width, height)

    def show(self, frame, detections):
        fit = fit_for_window((frame.shape[1], frame.shape[0]), self.current_window_size(), PIXELS_PER_POINT)
        image = render_fit(frame, fit)
        ui = fit.ui_scale
        self.draw_overlay(image, fit, detections, self.court_lines_shown)
        if self.reconnector is not None:
            label(image, RECONNECTING_MESSAGE, (round(10 * ui), round(10 * ui)), size=TEXT_SIZE,
                  colour=YELLOW, thickness=TEXT_THICKNESS, ui_scale=ui)
        elif self.waiting_for_toss:
            label(image, "PAUSED", (round(10 * ui), round(10 * ui)),
                  size=TEXT_SIZE, thickness=TEXT_THICKNESS, ui_scale=ui)
        elif self.toss_result is not None:
            text, shown_at = self.toss_result
            if time.monotonic() - shown_at < TOSS_RESULT_SECONDS:
                label(image, text, (round(10 * ui), round(10 * ui)), size=TEXT_SIZE,
                      colour=YELLOW, thickness=TEXT_THICKNESS, ui_scale=ui)
        cv2.imshow(self.window, image)
        if not self.placing_started:
            self.camera_window_opened()

    def camera_window_opened(self):
        """After the first frame: places the camera window a few times while
        macOS settles, and tells the game service, so its scoreboard window
        comes to the front next to it."""
        self.placing_started = True
        last = len(PLACE_TIMES_MS) - 1
        for number, wait_ms in enumerate(PLACE_TIMES_MS):
            self.root.after(wait_ms, lambda first=number == 0, report=number == last:
                            self.place_camera_window(first, report))
        self.bus.publish(KEYS, key_event(CAMERA_SHOWN, SENDER))

    def draw_overlay(self, image, fit, detections, court_lines_shown=True):
        """Faint person boxes, court lines, contact dot, detection box with its
        confidence, and the countdown."""
        ui = fit.ui_scale
        for person in self.people:
            cv2.rectangle(image, fit.to_canvas((person.x1, person.y1)),
                          fit.to_canvas((person.x2, person.y2)), PERSON_GREY, screen_px(1, fit))
        for start, end in lines_to_draw(self.court_lines_px, court_lines_shown):
            cv2.line(image, fit.to_canvas(start), fit.to_canvas(end), GREEN,
                     screen_px(COURT_LINE_SCREEN_PX, fit), cv2.LINE_AA)

        # Where the shuttle first touched the floor: the call is made from here.
        contact = self.referee.contact
        if contact is not None:
            cv2.circle(image, fit.to_canvas(contact), screen_px(4, fit), RED, cv2.FILLED, cv2.LINE_AA)

        best = max(detections, key=lambda d: d.confidence, default=None)
        if best is None:
            return
        top_left = fit.to_canvas((best.x1, best.y1))
        bottom_right = fit.to_canvas((best.x2, best.y2))
        cv2.rectangle(image, top_left, bottom_right, GREEN, screen_px(2, fit))
        # The detector's confidence, just above the box.
        conf_text = f"{best.confidence:.2f}"
        (conf_w, _), _ = cv2.getTextSize(conf_text, FONT, 0.7 * ui, max(1, round(2 * ui)))
        conf_x = min(top_left[0], image.shape[1] - conf_w - round(12 * ui))
        label(image, conf_text,
              (max(0, conf_x), max(0, top_left[1] - round(30 * ui))),
              size=0.7, colour=GREEN, thickness=2, ui_scale=ui)

        seconds_left = self.referee.seconds_left
        if seconds_left is not None:
            text = f"{seconds_left:.1f}"
            # Right of the box, or left of it if it would run off the picture.
            (text_w, _), _ = cv2.getTextSize(text, FONT, TEXT_SIZE * ui, max(1, round(TEXT_THICKNESS * ui)))
            x = bottom_right[0] + round(6 * ui)
            if x + text_w + round(12 * ui) > image.shape[1]:
                x = top_left[0] - round(18 * ui) - text_w
            label(image, text, (x, top_left[1] - round(10 * ui)),
                  size=TEXT_SIZE, colour=YELLOW, thickness=TEXT_THICKNESS, ui_scale=ui)


def court_lines_in_pixels(homography):
    """The singles court outline and the net line, as (start, end) video pixels."""
    corners = COURT_CORNERS_M
    lines_m = [(corners[i], corners[(i + 1) % 4]) for i in range(4)]
    lines_m.append(((NET_X_M, 0.0), (NET_X_M, COURT_WIDTH_M)))
    return [(court_to_pixel(homography, a), court_to_pixel(homography, b)) for a, b in lines_m]
