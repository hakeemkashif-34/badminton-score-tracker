from badminton_tracker.rules.singles_game import Player, SinglesGame


def test_new_game_starts_at_zero_zero():
    game = SinglesGame(first_server=Player.A)

    assert game.score_for(Player.A) == 0
    assert game.score_for(Player.B) == 0


def test_rally_winner_scores_one_point():
    game = SinglesGame(first_server=Player.A)

    game.record_rally_won_by(Player.A)

    assert game.score_for(Player.A) == 1
    assert game.score_for(Player.B) == 0


def test_receiver_scores_when_they_win_the_rally():
    game = SinglesGame(first_server=Player.A)

    game.record_rally_won_by(Player.B)

    assert game.score_for(Player.A) == 0
    assert game.score_for(Player.B) == 1


def test_points_add_up_over_several_rallies():
    game = SinglesGame(first_server=Player.A)

    for rally_winner in [Player.A, Player.B, Player.A, Player.A]:
        game.record_rally_won_by(rally_winner)

    assert game.score_for(Player.A) == 3
    assert game.score_for(Player.B) == 1
