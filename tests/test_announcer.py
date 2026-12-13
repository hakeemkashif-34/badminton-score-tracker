from badminton_tracker.rules.singles_game import Player, SinglesGame
from badminton_tracker.scoreboard.announcer import build_score_call


def play_rallies(game, rally_winners):
    for rally_winner in rally_winners:
        game.record_rally_won_by(rally_winner)


def test_start_of_game_is_love_all():
    game = SinglesGame(first_server=Player.A)

    assert build_score_call(game) == "Love all. Player A serves from the right side."


def test_one_love_says_love_for_zero():
    game = SinglesGame(first_server=Player.A)
    play_rallies(game, [Player.A])  # 1-0

    assert build_score_call(game) == "1, love. Player A serves from the left side."


def test_love_one_when_server_has_zero():
    game = SinglesGame(first_server=Player.A)
    game.server = Player.A
    game.scores = {Player.A: 0, Player.B: 1}

    assert build_score_call(game) == "Love, 1. Player A serves from the right side."


def test_servers_score_is_said_first():
    game = SinglesGame(first_server=Player.A)
    game.scores = {Player.A: 10, Player.B: 11}
    game.server = Player.A

    assert build_score_call(game) == "10 to 11. Player A serves from the right side."


def test_normal_call_matches_the_example():
    game = SinglesGame(first_server=Player.A)
    game.scores = {Player.A: 11, Player.B: 10}

    assert build_score_call(game) == "11 to 10. Player A serves from the left side."


def test_tied_score_is_said_as_all():
    game = SinglesGame(first_server=Player.B)
    game.scores = {Player.A: 5, Player.B: 5}

    assert build_score_call(game) == "5 all. Player B serves from the left side."


def test_winner_is_announced_with_their_score_first():
    game = SinglesGame(first_server=Player.A)
    game.scores = {Player.A: 18, Player.B: 20}
    game.server = Player.B
    game.record_rally_won_by(Player.B)  # 18-21

    assert build_score_call(game) == "Game. Player B wins, 21 to 18."


def test_winner_announced_with_love():
    game = SinglesGame(first_server=Player.A)
    play_rallies(game, [Player.A] * 21)

    assert build_score_call(game) == "Game. Player A wins, 21, love."


# Out of bounds: "[[slnc 500]]" makes the Mac's say command pause for half a second.


def test_out_landing_says_out_of_bounds_first():
    from badminton_tracker.scoreboard.announcer import build_rally_call

    game = SinglesGame(first_server=Player.A)
    game.record_rally_won_by(Player.B)

    assert build_rally_call(game, out_of_bounds=True) == (
        "Out of bounds. [[slnc 500]] 1, love. Player B serves from the left side."
    )


def test_in_landing_says_only_the_score():
    from badminton_tracker.scoreboard.announcer import build_rally_call

    game = SinglesGame(first_server=Player.A)
    game.record_rally_won_by(Player.A)

    assert build_rally_call(game, out_of_bounds=False) == "1, love. Player A serves from the left side."


def test_out_landing_that_ends_the_game():
    from badminton_tracker.scoreboard.announcer import build_rally_call

    game = SinglesGame(first_server=Player.A)
    for _ in range(21):
        game.record_rally_won_by(Player.A)

    assert build_rally_call(game, out_of_bounds=True) == "Out of bounds. [[slnc 500]] Game. Player A wins, 21, love."
