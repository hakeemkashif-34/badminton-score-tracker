import pytest

from badminton_tracker.rules.singles_game import GameOverError, Player, SinglesGame


def play_to_score(game, points_for_a, points_for_b):
    """Reach a score by alternating rallies so neither player wins early."""
    rallies_left = {Player.A: points_for_a, Player.B: points_for_b}
    while rallies_left[Player.A] > 0 or rallies_left[Player.B] > 0:
        for player in (Player.A, Player.B):
            if rallies_left[player] > 0:
                game.record_rally_won_by(player)
                rallies_left[player] -= 1


def test_new_game_is_not_over():
    game = SinglesGame(first_server=Player.A)

    assert game.is_game_over is False
    assert game.winner is None


def test_twenty_one_with_two_point_lead_wins():
    game = SinglesGame(first_server=Player.A)
    play_to_score(game, 20, 15)

    game.record_rally_won_by(Player.A)  # 21-15

    assert game.is_game_over is True
    assert game.winner == Player.A


def test_game_is_not_over_at_twenty():
    game = SinglesGame(first_server=Player.A)
    play_to_score(game, 20, 15)

    assert game.is_game_over is False


def test_player_b_can_win():
    game = SinglesGame(first_server=Player.A)
    play_to_score(game, 10, 21)

    assert game.winner == Player.B


def test_twenty_one_twenty_does_not_end_deuce():
    game = SinglesGame(first_server=Player.A)
    play_to_score(game, 20, 20)

    game.record_rally_won_by(Player.A)  # 21-20

    assert game.is_game_over is False


def test_two_point_lead_after_deuce_wins():
    game = SinglesGame(first_server=Player.A)
    play_to_score(game, 20, 20)

    game.record_rally_won_by(Player.B)  # 20-21
    game.record_rally_won_by(Player.B)  # 20-22

    assert game.is_game_over is True
    assert game.winner == Player.B


def test_deuce_can_continue_past_twenty_one():
    game = SinglesGame(first_server=Player.A)
    play_to_score(game, 27, 27)

    game.record_rally_won_by(Player.A)  # 28-27

    assert game.is_game_over is False


def test_game_is_not_over_at_twenty_nine_all():
    game = SinglesGame(first_server=Player.A)
    play_to_score(game, 29, 29)

    assert game.is_game_over is False


def test_thirty_wins_at_twenty_nine_all():
    game = SinglesGame(first_server=Player.A)
    play_to_score(game, 29, 29)

    game.record_rally_won_by(Player.B)  # 29-30, only a 1 point lead

    assert game.is_game_over is True
    assert game.winner == Player.B


def test_no_points_after_game_over():
    game = SinglesGame(first_server=Player.A)
    play_to_score(game, 21, 0)

    with pytest.raises(GameOverError):
        game.record_rally_won_by(Player.B)

    assert game.score_for(Player.A) == 21
    assert game.score_for(Player.B) == 0
