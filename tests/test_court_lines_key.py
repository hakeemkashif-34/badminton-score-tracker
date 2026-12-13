"""L hides or shows the drawn court lines, so the tape itself can be checked."""

from badminton_tracker.referee.game_keys import GAME_CONTROLS, lines_to_draw

LINES = [((0, 0), (100, 0)), ((100, 0), (100, 50))]


def test_lines_are_drawn_when_shown():
    assert lines_to_draw(LINES, shown=True) == LINES


def test_no_lines_are_drawn_when_hidden():
    assert lines_to_draw(LINES, shown=False) == []


def test_l_is_in_the_controls_panel():
    assert ("L", "Show / hide court lines") in [(key, text) for key, text, _ in GAME_CONTROLS]


def test_v_is_still_in_the_controls_panel():
    assert "V" in [key for key, _, _ in GAME_CONTROLS]
