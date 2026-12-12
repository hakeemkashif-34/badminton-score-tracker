"""Split the screen: camera window on the left two thirds, scoreboard on the rest.

Both get the full height, so together they fill the screen.
"""

from typing import NamedTuple

CAMERA_SHARE = 2 / 3


class WindowPlace(NamedTuple):
    x: int
    y: int
    width: int
    height: int


def split_screen(screen_width, screen_height):
    camera_width = round(screen_width * CAMERA_SHARE)
    camera = WindowPlace(0, 0, camera_width, screen_height)
    scoreboard = WindowPlace(camera_width, 0, screen_width - camera_width, screen_height)
    return camera, scoreboard
