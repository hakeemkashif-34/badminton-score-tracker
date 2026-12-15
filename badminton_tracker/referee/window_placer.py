"""Puts a window exactly where split_places says, on macOS, and says where it went.

The camera window (OpenCV, in the detector) and the scoreboard window
(Tkinter, in the game service) are separate programs. macOS can open a
program's window behind others, or move it when it opens. So each program,
a few times in its first seconds:

1. brings itself to the front (the first time),
2. finds its own window by its title and sets its frame through AppKit,
3. reads the frame back.

Then it prints one line with where the window is and the screen it used.
Off a Mac, or if AppKit can't find the window, the Tk or OpenCV placement
is used instead.
"""

from badminton_tracker.referee.screen_split import WindowPlace

# When to place the window, after it first shows. Then the line is printed.
PLACE_TIMES_MS = (300, 1200, 3000)


def cocoa_frame(place, area):
    """(x, y, width, height) of the whole window, title bar included, measured
    from the bottom-left of the screen as macOS does."""
    frame_height = place.height + area.title_bar
    return (place.x, area.screen_height - place.y - frame_height, place.width, frame_height)


def _appkit():
    try:
        import AppKit
    except ImportError:
        return None
    return AppKit


def mac_place(title, place, area, activate, appkit=_appkit):
    """Places this program's window called title. Where it ended up, as a
    WindowPlace, or None off a Mac or if the window isn't found."""
    if callable(appkit):
        appkit = appkit()
    if appkit is None:
        return None
    window = next((w for w in appkit.NSApplication.sharedApplication().windows() if w.title() == title), None)
    if window is None:
        return None
    if activate:
        appkit.NSRunningApplication.currentApplication().activateWithOptions_(
            appkit.NSApplicationActivateIgnoringOtherApps)
    window.setFrame_display_(appkit.NSMakeRect(*cocoa_frame(place, area)), True)
    window.orderFrontRegardless()
    frame = window.frame()
    inside = window.contentRectForFrameRect_(frame)
    top = area.screen_height - (frame.origin.y + frame.size.height)
    return WindowPlace(round(frame.origin.x), round(top), round(inside.size.width), round(inside.size.height))


def mac_bring_to_front(title, appkit=_appkit):
    """Brings this program and its window called title to the front.
    False off a Mac or if the window isn't found."""
    if callable(appkit):
        appkit = appkit()
    if appkit is None:
        return False
    window = next((w for w in appkit.NSApplication.sharedApplication().windows() if w.title() == title), None)
    if window is None:
        return False
    appkit.NSRunningApplication.currentApplication().activateWithOptions_(
        appkit.NSApplicationActivateIgnoringOtherApps)
    window.orderFrontRegardless()
    return True


def _where(place):
    return f"x={place.x} y={place.y} width={place.width} height={place.height}"


def placement_line(name, asked, got, area, how):
    """One line for the terminal: where the window is, and the screen it used."""
    line = f"{name}: {_where(got)}"
    if got != asked:
        line += f" (asked for {_where(asked)})"
    return (f"{line}, screen {area.screen_width}x{area.screen_height}, "
            f"usable {area.width}x{area.height} at x={area.x} y={area.y}, title bar {area.title_bar}, placed by {how}")
