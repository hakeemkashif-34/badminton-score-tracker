"""Serving quadrant as seen from the camera.

    +-----+-----+
    |  1  |  2  |      Player A is on the left half, Player B on the right.
    +-----+-----+      The net runs down the middle.
    |  3  |  4  |
    +-----+-----+
       camera
"""

from badminton_tracker.rules.court_layout import Quadrant, serving_quadrant
from badminton_tracker.rules.singles_game import Player, ServiceCourt, SinglesGame


def test_player_a_serving_from_right_side_is_quadrant_3():
    game = SinglesGame(first_server=Player.A)  # 0-0, A serves from right

    assert game.service_court == ServiceCourt.RIGHT
    assert serving_quadrant(game) == Quadrant.BOTTOM_LEFT
    assert serving_quadrant(game).value == 3


def test_player_a_serving_from_left_side_is_quadrant_1():
    game = SinglesGame(first_server=Player.A)
    game.record_rally_won_by(Player.A)  # 1-0, A serves from left

    assert game.service_court == ServiceCourt.LEFT
    assert serving_quadrant(game) == Quadrant.TOP_LEFT
    assert serving_quadrant(game).value == 1


def test_player_b_serving_from_right_side_is_quadrant_2():
    game = SinglesGame(first_server=Player.B)  # 0-0, B serves from right

    assert game.service_court == ServiceCourt.RIGHT
    assert serving_quadrant(game) == Quadrant.TOP_RIGHT
    assert serving_quadrant(game).value == 2


def test_player_b_serving_from_left_side_is_quadrant_4():
    game = SinglesGame(first_server=Player.A)
    game.record_rally_won_by(Player.B)  # 0-1, B serves from left

    assert game.service_court == ServiceCourt.LEFT
    assert serving_quadrant(game) == Quadrant.BOTTOM_RIGHT
    assert serving_quadrant(game).value == 4
