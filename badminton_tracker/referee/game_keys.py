"""Keys that only exist in run_game, added to the scoreboard's controls panel."""

from badminton_tracker.scoreboard import theme

# (key, description, colour), shown before Esc in the H controls panel.
GAME_CONTROLS = [
    ("V", "Split / full-screen score", theme.TEXT),
    ("L", "Show / hide court lines", theme.TEXT),
]


# In a game, Esc ends the game: the match is saved and the phones get the report.
END_GAME_CONTROL = ("Esc", "End game", theme.TEXT)


def game_controls(scoreboard_controls):
    """The scoreboard's controls with V and L added and Esc called End game.
    The scoreboard's own list isn't changed, so the manual scoreboard still says Quit."""
    return scoreboard_controls[:-1] + GAME_CONTROLS + [END_GAME_CONTROL]


def lines_to_draw(court_lines, shown):
    """L hides the drawn lines, so the real tape can be seen under the shuttle."""
    return court_lines if shown else []

# Keys typed in one service's window that are sent to the other service,
# so keys work in either window. Esc is sent by quitting.
SHARED_KEYS = {"a", "b", "u", "n", "f", "h", "v", "l"}
