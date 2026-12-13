"""Keys that only exist in run_game, added to the scoreboard's controls panel."""

from badminton_tracker.scoreboard import theme

# (key, description, colour), shown before Esc in the H controls panel.
GAME_CONTROLS = [
    ("V", "Split / full-screen score", theme.TEXT),
    ("L", "Show / hide court lines", theme.TEXT),
]


def lines_to_draw(court_lines, shown):
    """L hides the drawn lines, so the real tape can be seen under the shuttle."""
    return court_lines if shown else []

# Keys typed in one service's window that are sent to the other service,
# so keys work in either window. Esc is sent by quitting.
SHARED_KEYS = {"a", "b", "u", "n", "f", "h", "v", "l"}
