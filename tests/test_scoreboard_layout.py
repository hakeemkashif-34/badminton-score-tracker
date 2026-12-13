"""Scoreboard sizes for any window shape, so it fills the window it gets."""

import pytest

from badminton_tracker.rules.singles_game import Player
from badminton_tracker.scoreboard.layout import (
    LIVE_LABEL,
    REPLAY_LABEL,
    game_label,
    COURT_LENGTH,
    COURT_WIDTH,
    DRAWN_SHORT_SERVICE_LINE_FROM_NET,
    scoreboard_layout,
)

SIZES = [(1440, 900), (480, 900), (480, 870), (800, 500), (2560, 1440), (300, 1000)]


def inside(rect, width, height):
    return 0 <= rect.x1 < rect.x2 <= width and 0 <= rect.y1 < rect.y2 <= height


@pytest.mark.parametrize("width, height", SIZES)
def test_every_panel_is_inside_the_window(width, height):
    layout = scoreboard_layout(width, height)

    for rect in (layout.score, layout.court, layout.message, layout.button, *layout.cards.values()):
        assert inside(rect, width, height)


@pytest.mark.parametrize("width, height", SIZES)
def test_panels_go_top_to_bottom_without_overlap(width, height):
    layout = scoreboard_layout(width, height)

    assert layout.score.y2 <= layout.court.y1
    assert layout.court.y2 <= layout.message.y1
    assert layout.message.y2 <= layout.button.y1


@pytest.mark.parametrize("width, height", SIZES)
def test_fills_the_window_height(width, height):
    layout = scoreboard_layout(width, height)

    assert layout.score.y1 == pytest.approx(layout.gap)
    assert layout.button.y2 == pytest.approx(height - layout.gap)


@pytest.mark.parametrize("width, height", SIZES)
def test_score_fits_its_card(width, height):
    layout = scoreboard_layout(width, height)
    card = layout.cards[Player.A]

    # "21" is about 1.15 times the font size wide in bold Helvetica.
    assert 1.15 * layout.digit_font <= 0.8 * card.width
    assert layout.name_font + layout.digit_font <= card.height


def test_wide_window_puts_the_cards_side_by_side():
    layout = scoreboard_layout(1440, 900)

    assert not layout.cards_stacked
    assert layout.cards[Player.A].x2 < layout.cards[Player.B].x1


def test_tall_window_stacks_the_cards():
    layout = scoreboard_layout(480, 900)

    assert layout.cards_stacked
    assert layout.cards[Player.A].y2 < layout.cards[Player.B].y1


def test_full_screen_keeps_its_shape():
    """1440 x 900: unit = 1% of the height, score panel about as tall as before."""
    layout = scoreboard_layout(1440, 900)

    assert layout.unit == pytest.approx(9)
    assert layout.score.height == pytest.approx(218, abs=10)
    assert layout.court.height == pytest.approx(481, abs=10)


# Bigger court drawing. Before this change the court was drawn at
# 65.6 px per metre full screen and 28.7 px per metre beside the camera.


def test_court_drawing_is_bigger_full_screen():
    assert scoreboard_layout(1440, 900).court_drawing.pixels_per_metre >= 1.08 * 65.6


def test_court_drawing_is_bigger_beside_the_camera():
    assert scoreboard_layout(480, 870).court_drawing.pixels_per_metre >= 1.05 * 28.7


@pytest.mark.parametrize("width, height, digits_before", [(1440, 900, 135), (480, 870, 175)])
def test_score_numbers_stay_about_the_same_size(width, height, digits_before):
    assert scoreboard_layout(width, height).digit_font >= 0.94 * digits_before


def test_bigger_window_gets_bigger_text():
    small = scoreboard_layout(480, 450)
    big = scoreboard_layout(480, 900)

    assert big.digit_font > small.digit_font


def test_court_drawing_uses_the_panel_width_in_a_tall_window():
    layout = scoreboard_layout(480, 900)
    court = layout.court_drawing

    assert court.pixels_per_metre * COURT_LENGTH >= 0.6 * layout.court.width
    assert court.top >= layout.court.y1
    assert court.top + court.pixels_per_metre * COURT_WIDTH <= layout.court.y2


# Service boxes in the drawing


def test_drawn_short_service_lines_are_a_third_as_far_from_the_net():
    """Half of the earlier 1.32 m: a third of the real 1.98 m."""
    assert DRAWN_SHORT_SERVICE_LINE_FROM_NET == pytest.approx(0.66)


def test_real_court_measurements_are_unchanged():
    from badminton_tracker.camera.check_screen import SHORT_SERVICE_LINE_FROM_NET_M
    from badminton_tracker.court.geometry import COURT_LENGTH_M, COURT_WIDTH_M, NET_X_M

    assert SHORT_SERVICE_LINE_FROM_NET_M == 1.98
    assert (COURT_LENGTH_M, COURT_WIDTH_M, NET_X_M) == (13.4, 5.18, 6.7)


# ----- The LIVE or REPLAY label above the 2 scores -----

def test_label_texts():
    assert LIVE_LABEL == "LIVE"
    assert REPLAY_LABEL == "REPLAY"


def test_live_game_shows_live():
    assert game_label(replay=False) == "LIVE"


def test_replay_shows_replay():
    assert game_label(replay=True) == "REPLAY"


def test_no_label_unless_asked_for():
    """The manual scoreboard (run_scoreboard.py) has no label."""
    assert scoreboard_layout(1440, 900).label is None
    assert scoreboard_layout(480, 900).label is None


@pytest.mark.parametrize("width, height", [(1440, 900), (480, 900), (640, 1080)])
def test_label_sits_above_both_scores(width, height):
    layout = scoreboard_layout(width, height, labelled=True)
    label = layout.label

    assert layout.score.y1 <= label.y1
    assert layout.score.x1 <= label.x1 and label.x2 <= layout.score.x2
    for card in layout.cards.values():
        assert label.y2 <= card.y1
    assert 0 < layout.label_font <= label.height


@pytest.mark.parametrize("width, height", [(1440, 900), (480, 900)])
def test_label_is_small(width, height):
    layout = scoreboard_layout(width, height, labelled=True)

    assert layout.label_font < 0.5 * layout.name_font
    assert layout.cards[Player.A].height > 0.85 * scoreboard_layout(width, height).cards[Player.A].height


@pytest.mark.parametrize("width, height", [(1440, 900), (480, 900)])
def test_scores_still_fit_with_the_label(width, height):
    layout = scoreboard_layout(width, height, labelled=True)

    for card in layout.cards.values():
        assert layout.score.y1 <= card.y1 and card.y2 <= layout.score.y2
    card = layout.cards[Player.A]
    assert layout.name_font + layout.digit_font <= card.height
