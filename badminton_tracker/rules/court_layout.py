"""Where the server stands, as seen from the camera.

The camera sits below the bottom edge of the image. The net runs down
the middle, with Player A on the left half and Player B on the right half.

    +-----+-----+
    |  1  |  2  |
    +-----+-----+
    |  3  |  4  |
    +-----+-----+
       camera

Each player's left and right are from their own point of view, facing
the net. Player A faces right, so A's right side is the bottom of the
image. Player B faces left, so B's right side is the top.
"""

from enum import Enum

from badminton_tracker.rules.singles_game import Player, ServiceCourt


class Quadrant(Enum):
    TOP_LEFT = 1
    TOP_RIGHT = 2
    BOTTOM_LEFT = 3
    BOTTOM_RIGHT = 4


SERVING_QUADRANTS = {
    (Player.A, ServiceCourt.LEFT): Quadrant.TOP_LEFT,
    (Player.A, ServiceCourt.RIGHT): Quadrant.BOTTOM_LEFT,
    (Player.B, ServiceCourt.LEFT): Quadrant.BOTTOM_RIGHT,
    (Player.B, ServiceCourt.RIGHT): Quadrant.TOP_RIGHT,
}


def serving_quadrant(game):
    """The quadrant, seen from the camera, that the server serves from."""
    return SERVING_QUADRANTS[(game.server, game.service_court)]
