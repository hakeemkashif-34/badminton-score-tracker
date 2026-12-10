"""Court lines drawn back over the video, and click-to-locate.

If the calibration is right, the drawn lines sit on the real court lines.
Clicking anywhere shows which half it is in, IN or OUT, and how far it is
from the nearest singles boundary line.
"""

import cv2

from badminton_tracker.camera.display import (
    BLACK,
    CYAN,
    PLAYER_A_COLOUR,
    PLAYER_B_COLOUR,
    WHITE,
    label,
    to_screen,
)
from badminton_tracker.court.geometry import (
    COURT_LENGTH_M,
    COURT_WIDTH_M,
    NET_X_M,
    court_to_pixel,
    describe,
    locate,
)
from badminton_tracker.rules.singles_game import Player

SHORT_SERVICE_LINE_FROM_NET_M = 1.98
CENTRE_Y_M = COURT_WIDTH_M / 2

L, W, N, S = COURT_LENGTH_M, COURT_WIDTH_M, NET_X_M, SHORT_SERVICE_LINE_FROM_NET_M

# (start, end) in court metres
BOUNDARY_LINES = [((0, 0), (L, 0)), ((L, 0), (L, W)), ((L, W), (0, W)), ((0, W), (0, 0))]
SERVICE_LINES = [
    ((N - S, 0), (N - S, W)),  # Player A's short service line
    ((N + S, 0), (N + S, W)),  # Player B's short service line
    ((0, CENTRE_Y_M), (N - S, CENTRE_Y_M)),  # Player A's centre line
    ((N + S, CENTRE_Y_M), (L, CENTRE_Y_M)),  # Player B's centre line
]
NET_LINE = ((N, 0), (N, W))


class CheckScreen:
    name = "check"
    keys_help = "Click to check a point   C recalibrate"

    def __init__(self, homography):
        self.homography = homography
        self.clicked = None
        self.result = None

    def on_click(self, x, y):
        self.clicked = (x, y)
        self.result = locate(self.homography, (x, y))

    def on_key(self, key):
        return None

    def _line(self, image, scale, start, end, colour, thickness):
        a = to_screen(court_to_pixel(self.homography, start), scale)
        b = to_screen(court_to_pixel(self.homography, end), scale)
        cv2.line(image, a, b, colour, thickness, cv2.LINE_AA)

    def render(self, image, scale):
        for start, end in SERVICE_LINES:
            self._line(image, scale, start, end, WHITE, 1)
        for start, end in BOUNDARY_LINES:
            self._line(image, scale, start, end, CYAN, 2)
        self._line(image, scale, *NET_LINE, WHITE, 2)

        label(image, "CHECK: do the drawn lines sit on the court lines?", (10, 10))

        if self.result is not None:
            colour = PLAYER_A_COLOUR if self.result.half == Player.A else PLAYER_B_COLOUR
            point = to_screen(self.clicked, scale)
            cv2.circle(image, point, 9, colour, cv2.FILLED)
            cv2.circle(image, point, 9, BLACK, 2)
            y = image.shape[0] - 110
            y += label(image, describe(self.result), (10, y), size=0.8, colour=colour, thickness=2)
            label(
                image,
                f"Court position: {self.result.x_m:.2f} m along, {self.result.y_m:.2f} m across",
                (10, y + 4),
                size=0.5,
            )
        return image
