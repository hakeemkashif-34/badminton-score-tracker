import pytest

from badminton_tracker.rules.singles_game import Player, ServiceCourt, SinglesGame


@pytest.mark.parametrize("first_server", [Player.A, Player.B])
def test_chosen_player_serves_first(first_server):
    game = SinglesGame(first_server=first_server)

    assert game.server == first_server


def test_first_serve_is_from_the_right():
    game = SinglesGame(first_server=Player.A)

    assert game.service_court == ServiceCourt.RIGHT


def test_server_keeps_serving_after_winning_the_rally():
    game = SinglesGame(first_server=Player.A)

    game.record_rally_won_by(Player.A)

    assert game.server == Player.A


def test_server_changes_after_losing_the_rally():
    game = SinglesGame(first_server=Player.A)

    game.record_rally_won_by(Player.B)

    assert game.server == Player.B


def test_server_serves_from_left_when_their_score_is_odd():
    game = SinglesGame(first_server=Player.A)

    game.record_rally_won_by(Player.A)  # A has 1

    assert game.service_court == ServiceCourt.LEFT


def test_server_serves_from_right_when_their_score_is_even():
    game = SinglesGame(first_server=Player.A)

    game.record_rally_won_by(Player.A)
    game.record_rally_won_by(Player.A)  # A has 2

    assert game.service_court == ServiceCourt.RIGHT


def test_court_depends_on_the_servers_own_score_not_the_total():
    game = SinglesGame(first_server=Player.A)

    game.record_rally_won_by(Player.A)  # 1-0, A serves
    game.record_rally_won_by(Player.A)  # 2-0, A serves
    game.record_rally_won_by(Player.B)  # 2-1, B serves with 1 point

    assert game.server == Player.B
    assert game.service_court == ServiceCourt.LEFT


def test_new_server_with_even_score_serves_from_right():
    game = SinglesGame(first_server=Player.A)

    game.record_rally_won_by(Player.B)  # 0-1, B serves with 1
    game.record_rally_won_by(Player.A)  # 1-1, A serves with 1
    game.record_rally_won_by(Player.B)  # 1-2, B serves with 2

    assert game.server == Player.B
    assert game.service_court == ServiceCourt.RIGHT
