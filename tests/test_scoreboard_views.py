"""The scoreboard window has 2 views: the QR view and the score view.

It opens on the QR view, so a phone can scan the code before play. It
switches to the score view by itself: in a live game when F flips the
coin, in a replay when the first call is made. A small QR button on the
score view and a big Score button in the QR view's top right corner
switch by hand.
"""

from badminton_tracker.rules.singles_game import Player
from badminton_tracker.scoreboard.layout import scoreboard_layout
from badminton_tracker.scoreboard.qr_view import (
    QR,
    SCORE,
    ViewSwitch,
    qr_button_rect,
    qr_view_layout,
)

HEADLINE = "Follow the game live on your phone 📱"
MODULES = 33  # a QR code of the IP link, with its white border


def test_opens_on_the_qr_view():
    assert ViewSwitch(replay=False).view == QR
    assert ViewSwitch(replay=True).view == QR


def test_live_game_switches_to_the_score_on_f():
    views = ViewSwitch(replay=False)

    views.on_key("a")
    assert views.view == QR
    views.on_key("f")
    assert views.view == SCORE


def test_replay_switches_to_the_score_on_the_first_call():
    views = ViewSwitch(replay=True)

    views.on_key("f")  # no coin toss in a replay
    views.on_rallies(0)
    assert views.view == QR
    views.on_rallies(1)
    assert views.view == SCORE


def test_it_only_switches_by_itself_once():
    views = ViewSwitch(replay=True)
    views.on_rallies(1)
    views.toggle()  # back to the QR by hand

    views.on_rallies(2)

    assert views.view == QR


def test_the_buttons_switch_both_ways():
    views = ViewSwitch(replay=False)

    views.toggle()
    assert views.view == SCORE
    views.toggle()
    assert views.view == QR


def test_a_game_already_going_opens_on_the_score():
    # The game service was started again mid-game: it picks up the score.
    assert ViewSwitch(replay=False, toss_done=True).view == SCORE
    assert ViewSwitch(replay=True, rallies=3).view == SCORE
    assert ViewSwitch(replay=True, rallies=0).view == QR


RIGHT_THIRD = (490, 903)  # the scoreboard window on a MacBook Air


def test_qr_code_is_big_and_centred_but_leaves_room():
    width, height = RIGHT_THIRD
    view = qr_view_layout(width, height, MODULES)

    size = view.square * MODULES
    assert 0.6 * width <= size <= 0.72 * width
    assert abs((view.qr_x + size / 2) - width / 2) <= 1


def test_the_score_button_is_big_and_in_the_top_right_corner():
    width, height = RIGHT_THIRD
    view = qr_view_layout(width, height, MODULES)
    controls_height = scoreboard_layout(width, height, labelled=True).button.height

    assert view.button.height >= 2 * controls_height
    assert view.button.width >= 0.3 * width
    assert view.button.y1 <= 0.03 * height
    assert width - view.button.x2 <= 0.03 * width


def test_the_2_lines_are_below_the_button_and_above_the_code():
    width, height = RIGHT_THIRD
    view = qr_view_layout(width, height, MODULES)

    assert view.button.y2 < view.headline_y - view.headline_font / 2
    assert view.headline_y < view.scan_y < view.qr_y
    assert view.qr_y + view.square * MODULES <= height


def test_the_headline_fits_on_one_line():
    for width, height in (RIGHT_THIRD, (1440, 900), (360, 700)):
        view = qr_view_layout(width, height, MODULES)

        assert view.headline_font * 0.6 * len(HEADLINE) <= width


def test_a_short_wide_window_still_fits_the_code():
    view = qr_view_layout(1440, 500, MODULES)

    assert view.qr_y + view.square * MODULES <= 500
    assert view.button.y2 < view.headline_y


def test_qr_button_is_small_and_bottom_left_on_the_score_view():
    layout = scoreboard_layout(*RIGHT_THIRD, labelled=True)

    button = qr_button_rect(layout)

    assert (button.y1, button.y2) == (layout.button.y1, layout.button.y2)  # the Controls button's row
    assert button.x1 == layout.message.x1
    assert button.width < layout.button.width
    assert button.x2 < layout.button.x1  # no overlap
