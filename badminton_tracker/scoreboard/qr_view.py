"""The scoreboard window's QR view: 2 short lines and a big QR code that
opens the phone scoreboard, shown before play.

The window opens on the QR view and switches to the score view by itself:
in a live game when F flips the coin, in a replay when the first call is
made. A Score button on the QR view and a small QR button on the score
view switch by hand.
"""

from typing import NamedTuple

from badminton_tracker.phone_link.links import WINDOW_LINES
from badminton_tracker.scoreboard.layout import Rect

QR, SCORE = "qr", "score"
CHAR_WIDTH = 0.6  # a character's width, as a share of the font size (a little wide, to be safe)


class ViewSwitch:
    def __init__(self, replay, toss_done=False, rallies=0):
        """toss_done and rallies: a game already going (the game service
        started again) opens on the score."""
        self.replay = replay
        going = rallies > 0 or (toss_done and not replay)
        self.view = SCORE if going else QR
        self.switched_by_itself = going

    def _to_score(self):
        if not self.switched_by_itself:
            self.switched_by_itself = True
            self.view = SCORE

    def on_key(self, key):
        """F flips the coin in a live game."""
        if key == "f" and not self.replay:
            self._to_score()

    def on_rallies(self, rallies):
        """The number of calls so far. The first one shows the score."""
        if rallies > 0:
            self._to_score()

    def toggle(self):
        """The QR or Score button."""
        self.view = SCORE if self.view == QR else QR


class QrViewLayout(NamedTuple):
    headline_y: float  # centre of the first line
    headline_font: float
    scan_y: float  # centre of the second line
    scan_font: float
    qr_x: float  # top-left of the QR code
    qr_y: float
    square: int  # pixels per QR square
    button: Rect  # the Score button


def qr_view_layout(width, height, modules):
    """modules: the QR code's squares across, border included."""
    unit = min(width, height) / 100
    gap = 2 * unit
    headline = WINDOW_LINES[0]
    headline_font = min(5 * unit, 0.92 * width / (CHAR_WIDTH * len(headline)))
    scan_font = 0.75 * headline_font
    headline_y = 3 * gap + headline_font / 2
    scan_y = headline_y + headline_font / 2 + gap + scan_font / 2
    qr_top = scan_y + scan_font / 2 + 2 * gap

    button_height = 4.2 * unit
    button = Rect(width - gap - 18 * unit, height - gap - button_height, width - gap, height - gap)
    room = button.y1 - gap - qr_top
    square = max(1, int(min(0.88 * width, room) // modules))
    size = square * modules
    qr_x = round((width - size) / 2)
    qr_y = qr_top + max(0, (room - size) / 2) / 2  # a little lower when there is spare room
    return QrViewLayout(headline_y, headline_font, scan_y, scan_font, qr_x, qr_y, square, button)


def qr_button_rect(layout):
    """The small QR button on the score view: bottom left, on the Controls button's row."""
    left = layout.message.x1
    return Rect(left, layout.button.y1, left + 10 * layout.unit, layout.button.y2)
