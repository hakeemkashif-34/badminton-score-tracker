import pytest

from badminton_tracker.rules.singles_game import (
    NothingToUndoError,
    Player,
    ServiceCourt,
    SinglesGame,
)


def test_undo_removes_the_last_point():
    game = SinglesGame(first_server=Player.A)
    game.record_rally_won_by(Player.A)
    game.record_rally_won_by(Player.B)

    game.undo_last_point()

    assert game.score_for(Player.A) == 1
    assert game.score_for(Player.B) == 0


def test_undo_restores_the_previous_server_and_court():
    game = SinglesGame(first_server=Player.A)
    game.record_rally_won_by(Player.A)  # 1-0, A serves from left
    game.record_rally_won_by(Player.B)  # 1-1, B serves from left

    game.undo_last_point()

    assert game.server == Player.A
    assert game.service_court == ServiceCourt.LEFT


def test_undo_back_to_the_start_restores_first_server():
    game = SinglesGame(first_server=Player.B)
    game.record_rally_won_by(Player.A)

    game.undo_last_point()

    assert game.score_for(Player.A) == 0
    assert game.server == Player.B
    assert game.service_court == ServiceCourt.RIGHT


def test_undo_several_points_in_a_row():
    game = SinglesGame(first_server=Player.A)
    for rally_winner in [Player.A, Player.B, Player.B, Player.A]:
        game.record_rally_won_by(rally_winner)

    game.undo_last_point()
    game.undo_last_point()

    assert game.score_for(Player.A) == 1
    assert game.score_for(Player.B) == 1
    assert game.server == Player.B


def test_undo_after_game_over_reopens_the_game():
    game = SinglesGame(first_server=Player.A)
    for _ in range(21):
        game.record_rally_won_by(Player.A)
    assert game.is_game_over is True

    game.undo_last_point()

    assert game.is_game_over is False
    assert game.score_for(Player.A) == 20
    game.record_rally_won_by(Player.B)  # play can continue
    assert game.score_for(Player.B) == 1


def test_undo_with_no_points_raises_an_error():
    game = SinglesGame(first_server=Player.A)

    with pytest.raises(NothingToUndoError):
        game.undo_last_point()
