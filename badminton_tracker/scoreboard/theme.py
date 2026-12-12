"""Colours and fonts for the scoreboard, all in one place."""

from badminton_tracker.rules.singles_game import Player

BACKGROUND = "#000000"
PANEL_FILL = "#0c0c0f"
PANEL_BORDER = "#2a2a30"
TEXT = "#ffffff"
MUTED_TEXT = "#8a8a94"

PLAYER_COLOURS = {
    Player.A: "#2f8cff",  # electric blue
    Player.B: "#ff8a1f",  # orange
}

KEY_HIGHLIGHT = "#50dc50"  # green, the same as the court outline on the camera window

COURT_SURFACE = "#1b5e3b"  # dark green
COURT_LINE = "#f2f2f2"
NET = "#e6e6e6"

FONT_FAMILY = "Helvetica"


def font(size_in_pixels, weight="normal"):
    """A Tk font. A negative size means pixels, so text scales with the screen."""
    return (FONT_FAMILY, -int(size_in_pixels), weight)
