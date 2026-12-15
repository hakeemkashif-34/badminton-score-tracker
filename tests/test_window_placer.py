"""Each window (camera and scoreboard) is its own program. On macOS, each
brings itself to the front, sets its own window's frame through AppKit,
reads it back, and prints one line with where it ended up.

A fake AppKit stands in, so these run on any machine.
"""

from types import SimpleNamespace

from badminton_tracker.referee.screen_split import ScreenArea, split_places
from badminton_tracker.referee.window_placer import (
    PLACE_TIMES_MS,
    cocoa_frame,
    mac_place,
    placement_line,
)

# A MacBook Air: 1470 x 956 screen, menu bar 33, Dock 40, title bar 28.
AREA = ScreenArea(x=0, y=33, width=1470, height=883, title_bar=28, screen_width=1470, screen_height=956)
CAMERA, SCOREBOARD = split_places(AREA)


def test_cocoa_frames_fill_the_usable_screen():
    # macOS measures from the bottom-left, and a frame includes the title bar.
    assert cocoa_frame(CAMERA, AREA) == (0, 40, 980, 883)
    assert cocoa_frame(SCOREBOARD, AREA) == (980, 40, 490, 883)


def test_it_is_placed_a_few_times_while_macos_settles():
    assert len(PLACE_TIMES_MS) >= 3
    assert list(PLACE_TIMES_MS) == sorted(PLACE_TIMES_MS)
    assert PLACE_TIMES_MS[-1] >= 2000


def test_one_line_says_where_the_window_is_and_the_screen_it_used():
    line = placement_line("Camera window", CAMERA, CAMERA, AREA, "macOS")

    assert line.startswith("Camera window: x=0 y=33 width=980 height=855")
    assert "screen 1470x956" in line
    assert "usable 1470x883 at x=0 y=33" in line
    assert "title bar 28" in line
    assert "macOS" in line
    assert "\n" not in line


def test_the_line_shows_what_was_asked_when_it_differs():
    got = CAMERA._replace(y=61)

    line = placement_line("Camera window", CAMERA, got, AREA, "macOS")

    assert "x=0 y=61" in line
    assert "asked for x=0 y=33 width=980 height=855" in line


class FakeRect(SimpleNamespace):
    pass


def rect(x, y, width, height):
    return FakeRect(origin=SimpleNamespace(x=x, y=y), size=SimpleNamespace(width=width, height=height))


class FakeWindow:
    def __init__(self, title):
        self._title = title
        self._frame = rect(200, 300, 400, 300)
        self.in_front = False

    def title(self):
        return self._title

    def setFrame_display_(self, frame, display):
        self._frame = frame

    def frame(self):
        return self._frame

    def contentRectForFrameRect_(self, frame):
        return rect(frame.origin.x, frame.origin.y, frame.size.width, frame.size.height - 28)

    def orderFrontRegardless(self):
        self.in_front = True


def fake_appkit(windows):
    activated = []
    app = SimpleNamespace(windows=lambda: windows)
    return activated, SimpleNamespace(
        NSApplication=SimpleNamespace(sharedApplication=lambda: app),
        NSRunningApplication=SimpleNamespace(currentApplication=lambda: SimpleNamespace(
            activateWithOptions_=lambda options: activated.append(options))),
        NSApplicationActivateIgnoringOtherApps=2,
        NSMakeRect=rect,
    )


def test_mac_place_sets_the_frame_brings_it_to_front_and_reads_it_back():
    scoreboard = FakeWindow("Badminton Score Tracker")
    activated, appkit = fake_appkit([FakeWindow("Other"), scoreboard])

    got = mac_place("Badminton Score Tracker", SCOREBOARD, AREA, activate=True, appkit=appkit)

    frame = scoreboard.frame()
    assert (frame.origin.x, frame.origin.y, frame.size.width, frame.size.height) == (980, 40, 490, 883)
    assert scoreboard.in_front
    assert activated == [2]
    assert got == SCOREBOARD


def test_mac_place_only_activates_when_asked():
    activated, appkit = fake_appkit([FakeWindow("Badminton Score Tracker")])

    mac_place("Badminton Score Tracker", SCOREBOARD, AREA, activate=False, appkit=appkit)

    assert activated == []


def test_mac_place_without_the_window_gives_none():
    activated, appkit = fake_appkit([FakeWindow("Other")])

    assert mac_place("Badminton Score Tracker", SCOREBOARD, AREA, activate=True, appkit=appkit) is None


def test_mac_place_off_a_mac_gives_none():
    assert mac_place("Badminton Score Tracker", SCOREBOARD, AREA, activate=True, appkit=None) is None
