"""Camera window on the left, scoreboard on the right, filling the screen.

On a Mac the windows go below the menu bar and above the Dock, and each
window's title bar counts in its height, so neither runs off the screen.
"""

from badminton_tracker.referee.screen_split import ScreenArea, screen_area, split_places, split_screen

AIR = (1440, 900)


def test_camera_takes_the_left_two_thirds_at_full_height():
    camera, _ = split_screen(*AIR)

    assert (camera.x, camera.y, camera.width, camera.height) == (0, 0, 960, 900)


def test_scoreboard_takes_the_rest():
    _, scoreboard = split_screen(*AIR)

    assert (scoreboard.x, scoreboard.y, scoreboard.width, scoreboard.height) == (960, 0, 480, 900)


def test_no_gap_and_no_overlap():
    for width, height in [AIR, (1512, 982), (2560, 1440), (1366, 768)]:
        camera, scoreboard = split_screen(width, height)

        assert camera.x == 0
        assert camera.width + scoreboard.width == width
        assert scoreboard.x == camera.width
        assert camera.height == scoreboard.height == height


MAC = ScreenArea(x=0, y=33, width=1470, height=883, title_bar=28,
                 screen_width=1470, screen_height=956)  # menu bar 33, Dock 40


def test_windows_go_below_the_menu_bar():
    camera, scoreboard = split_places(MAC)

    assert camera.y == scoreboard.y == 33


def test_left_two_thirds_and_right_third():
    camera, scoreboard = split_places(MAC)

    assert (camera.x, camera.width) == (0, 980)
    assert (scoreboard.x, scoreboard.width) == (980, 490)


def test_the_title_bar_counts_in_the_height():
    camera, scoreboard = split_places(MAC)

    # The height given to a window is its inside: with the title bar it
    # ends exactly at the bottom of the usable screen.
    assert camera.height == scoreboard.height == 883 - 28
    assert camera.y + MAC.title_bar + camera.height == MAC.y + MAC.height


class FakeRoot:
    def winfo_screenwidth(self):
        return 1440

    def winfo_screenheight(self):
        return 900

    def wm_maxsize(self):
        return (1440, 875)


def test_screen_area_on_a_mac_uses_the_usable_area():
    area = screen_area(FakeRoot(), mac_screen=lambda: (0, 33, 1470, 883, 28, 1470, 956))

    assert area == MAC


def test_screen_area_without_macos_uses_tk():
    area = screen_area(FakeRoot(), mac_screen=lambda: None)

    assert area == ScreenArea(x=0, y=0, width=1440, height=875, title_bar=0, screen_width=1440, screen_height=900)


def test_screen_area_when_macos_fails_uses_tk():
    def broken():
        raise RuntimeError("no AppKit")

    assert screen_area(FakeRoot(), mac_screen=broken).height == 875
