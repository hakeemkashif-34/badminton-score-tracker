"""What the detector does with score events: pause before the toss,
cool down after a point by key, and show the toss result."""

from badminton_tracker.rules.singles_game import Player, SinglesGame
from badminton_tracker.services.events import score_event
from badminton_tracker.services.score_follower import ScoreFollower


class FakeReferee:
    def __init__(self):
        self.cooldowns = []
        self.resets = 0

    def start_cooldown(self, time):
        self.cooldowns.append(time)

    def reset_countdown(self):
        self.resets += 1


def game_with_points(points=0):
    game = SinglesGame(first_server=Player.A)
    for _ in range(points):
        game.record_rally_won_by(Player.A)
    return game


def test_starts_paused_for_the_coin_toss():
    assert ScoreFollower(FakeReferee()).waiting_for_toss is True


def test_toss_starts_play_and_resets_the_countdown():
    referee = FakeReferee()
    follower = ScoreFollower(referee)

    toss = follower.on_score(score_event(game_with_points(), "toss", "Heads. Player A serves first."), 5.0)

    assert follower.waiting_for_toss is False
    assert referee.resets == 1
    assert toss == "Heads. Player A serves first."


def test_point_by_key_starts_the_cooldown_at_the_frame_time():
    referee = FakeReferee()
    follower = ScoreFollower(referee)
    follower.on_score(score_event(game_with_points(), "toss"), 1.0)

    follower.on_score(score_event(game_with_points(1), "key"), 9.5)

    assert referee.cooldowns == [9.5]


def test_point_from_a_landing_does_not_start_another_cooldown():
    """The referee already started it when it made the call."""
    referee = FakeReferee()
    follower = ScoreFollower(referee)
    follower.on_score(score_event(game_with_points(), "toss"), 1.0)

    toss = follower.on_score(score_event(game_with_points(1), "landing"), 9.5)

    assert referee.cooldowns == []
    assert toss is None


def test_new_game_pauses_again():
    follower = ScoreFollower(FakeReferee())
    follower.on_score(score_event(game_with_points(), "toss"), 1.0)

    follower.on_score(score_event(None, "new_game"), 2.0)

    assert follower.waiting_for_toss is True


def test_restored_game_starts_play():
    referee = FakeReferee()
    follower = ScoreFollower(referee)

    follower.on_score(score_event(game_with_points(4), "restore"), 1.0)

    assert follower.waiting_for_toss is False
    assert referee.resets == 1


def test_restore_during_play_does_not_reset_the_countdown():
    referee = FakeReferee()
    follower = ScoreFollower(referee)
    follower.on_score(score_event(game_with_points(), "toss"), 1.0)

    follower.on_score(score_event(game_with_points(4), "restore"), 2.0)

    assert referee.resets == 1


def test_replay_starts_play_without_a_toss():
    referee = FakeReferee()
    follower = ScoreFollower(referee)

    text = follower.on_score(score_event(game_with_points(), "replay", "Replay. Player A serves first."), 0.0)

    assert follower.waiting_for_toss is False
    assert referee.resets == 1
    assert text == "Replay. Player A serves first."
