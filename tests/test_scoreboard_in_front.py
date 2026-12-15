"""The scoreboard window shows in front of the camera window when the game starts.

The 2 windows are separate programs. When the camera window shows its
first frame, the detector sends a "camera_shown" message on the key
channel. The game service then brings the scoreboard window to the front
and keeps it on top for the rest of the game, so the camera window can't
cover it.
"""

import sys
import types
from types import SimpleNamespace

try:
    import tkinter  # noqa: F401
except ImportError:  # only importing is needed here
    sys.modules["tkinter"] = types.ModuleType("tkinter")

from badminton_tracker.referee.game_keys import SHARED_KEYS
from badminton_tracker.referee.window_placer import PLACE_TIMES_MS, mac_bring_to_front
from badminton_tracker.services import detector_app
from badminton_tracker.services.events import CAMERA_SHOWN, KEYS, key_event
from badminton_tracker.services.game_window import GameWindow


class FakeBus:
    def __init__(self):
        self.sent = []

    def publish(self, channel, event):
        self.sent.append((channel, event))


class FakeRoot:
    def __init__(self):
        self.calls = []
        self.later = []

    def title(self):
        return "Badminton Score Tracker"

    def deiconify(self):
        self.calls.append("deiconify")

    def lift(self):
        self.calls.append("lift")

    def attributes(self, *args):
        self.calls.append(("attributes",) + args)

    def after(self, wait_ms, action):
        self.later.append((wait_ms, action))


def test_camera_shown_is_its_own_message_not_a_game_key():
    assert CAMERA_SHOWN not in SHARED_KEYS


def test_the_detector_says_when_the_camera_window_first_shows():
    bus = FakeBus()
    app = SimpleNamespace(bus=bus, root=FakeRoot(), placing_started=False,
                          place_camera_window=lambda first=False, report=False: None)

    detector_app.DetectorApp.camera_window_opened(app)

    assert bus.sent == [(KEYS, key_event(CAMERA_SHOWN, "detector"))]
    assert len(app.root.later) == len(PLACE_TIMES_MS)  # placement is unchanged


class FakeGame:
    def __init__(self):
        self.bus = FakeBus()
        self.root = FakeRoot()
        self.views = SimpleNamespace(on_key=lambda key: None)
        self.handled = []
        self.service = SimpleNamespace(handle_key=self.handled.append)
        self.in_front = 0

    def show_view(self):
        pass

    def keep_in_front(self):
        self.in_front += 1


def test_the_scoreboard_comes_to_the_front_when_the_camera_shows():
    game = FakeGame()

    GameWindow.handle_key(game, CAMERA_SHOWN, from_other=True)

    assert game.in_front == 1
    assert game.handled == []  # not a key for the game
    assert game.bus.sent == []  # not sent back


def test_keep_in_front_raises_the_window_and_keeps_it_on_top():
    game = SimpleNamespace(root=FakeRoot())
    raised = []

    GameWindow.keep_in_front(game, bring_to_front=raised.append)

    assert "lift" in game.root.calls
    assert ("attributes", "-topmost", True) in game.root.calls
    assert ("attributes", "-topmost", False) not in game.root.calls  # stays on top
    assert raised == ["Badminton Score Tracker"]


class FakeWindow:
    def __init__(self, title):
        self._title = title
        self.in_front = False

    def title(self):
        return self._title

    def orderFrontRegardless(self):
        self.in_front = True


def fake_appkit(windows):
    activated = []
    return activated, SimpleNamespace(
        NSApplication=SimpleNamespace(sharedApplication=lambda: SimpleNamespace(windows=lambda: windows)),
        NSRunningApplication=SimpleNamespace(currentApplication=lambda: SimpleNamespace(
            activateWithOptions_=activated.append)),
        NSApplicationActivateIgnoringOtherApps=2,
    )


def test_on_a_mac_the_scoreboard_program_comes_to_the_front():
    window = FakeWindow("Badminton Score Tracker")
    activated, appkit = fake_appkit([FakeWindow("Other"), window])

    assert mac_bring_to_front("Badminton Score Tracker", appkit=appkit) is True
    assert window.in_front
    assert activated == [2]


def test_off_a_mac_nothing_breaks():
    assert mac_bring_to_front("Badminton Score Tracker", appkit=None) is False
