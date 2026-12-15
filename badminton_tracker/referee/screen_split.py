"""Split the screen: camera window on the left two thirds, scoreboard on the rest.

Both get the full usable height, so together they fill the screen. On a
Mac that is below the menu bar and above the Dock, and each window's
title bar counts in its height, so neither window runs off the screen.
"""

from typing import NamedTuple

CAMERA_SHARE = 2 / 3


class WindowPlace(NamedTuple):
    """Where a window goes: x and y are the top-left corner of the whole
    window, title bar included. width and height are its inside."""
    x: int
    y: int
    width: int
    height: int


class ScreenArea(NamedTuple):
    """The part of the screen windows can use, from the top-left. title_bar
    is the height of a window's title bar. screen_width and screen_height
    are the whole screen, menu bar and Dock included."""
    x: int
    y: int
    width: int
    height: int
    title_bar: int
    screen_width: int = 0
    screen_height: int = 0


def split_screen(screen_width, screen_height):
    camera_width = round(screen_width * CAMERA_SHARE)
    camera = WindowPlace(0, 0, camera_width, screen_height)
    scoreboard = WindowPlace(camera_width, 0, screen_width - camera_width, screen_height)
    return camera, scoreboard


def split_places(area):
    """(camera, scoreboard) places that fill the usable area exactly."""
    camera_width = round(area.width * CAMERA_SHARE)
    height = area.height - area.title_bar
    camera = WindowPlace(area.x, area.y, camera_width, height)
    scoreboard = WindowPlace(area.x + camera_width, area.y, area.width - camera_width, height)
    return camera, scoreboard


def _mac_screen():
    """(x, y, width, height, title bar, screen width, screen height) of the
    main screen's usable area, measured from the top-left, or None when not on a Mac."""
    try:
        from AppKit import NSMakeRect, NSScreen, NSWindow, NSWindowStyleMaskTitled
    except ImportError:
        return None
    screen = NSScreen.mainScreen()
    full, usable = screen.frame(), screen.visibleFrame()
    # macOS measures from the bottom-left. The menu bar is the gap at the top.
    top = full.size.height - (usable.origin.y + usable.size.height)
    content = 100
    title_bar = NSWindow.frameRectForContentRect_styleMask_(
        NSMakeRect(0, 0, content, content), NSWindowStyleMaskTitled).size.height - content
    return (round(usable.origin.x), round(top), round(usable.size.width), round(usable.size.height),
            round(title_bar), round(full.size.width), round(full.size.height))


def screen_area(root, mac_screen=_mac_screen):
    """The usable screen. root is any Tk window, used when not on a Mac."""
    try:
        mac = mac_screen()
    except Exception:  # AppKit there but not working: use Tk's numbers
        mac = None
    if mac is not None:
        return ScreenArea(*mac)
    width = root.winfo_screenwidth()
    height = min(root.winfo_screenheight(), root.wm_maxsize()[1])
    return ScreenArea(0, 0, width, height, 0, width, root.winfo_screenheight())
