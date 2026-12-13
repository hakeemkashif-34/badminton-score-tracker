"""The messages the services send each other through Redis."""

import json

import pytest

from badminton_tracker.referee.rally import RallyCall
from badminton_tracker.rules.singles_game import Player, SinglesGame
from badminton_tracker.services.events import (
    KEYS,
    LANDINGS,
    SCORES,
    decode,
    encode,
    game_state,
    key_event,
    landing_event,
    landing_winner,
    restore_game,
    score_event,
)


def call(half, is_in, distance_m=0.4):
    winner = Player.B if (half == Player.A) == is_in else Player.A
    return RallyCall(winner, half, is_in, distance_m, is_in, distance_m)


# ----- Channels -----

def test_each_event_has_its_own_channel():
    assert len({LANDINGS, SCORES, KEYS}) == 3


# ----- Landing events -----

def test_landing_event_has_side_call_distance_and_time():
    event = landing_event(call(Player.B, is_in=True, distance_m=2.5), 12.4)

    assert event == {"type": "landing", "side": "B", "call": "IN", "distance_m": 2.5, "time": 12.4}


def test_out_landing_event():
    event = landing_event(call(Player.A, is_in=False, distance_m=0.6), 3.0)

    assert event["side"] == "A"
    assert event["call"] == "OUT"


@pytest.mark.parametrize("side, in_or_out, winner", [
    ("B", "IN", Player.A),
    ("A", "IN", Player.B),
    ("B", "OUT", Player.B),
    ("A", "OUT", Player.A),
])
def test_landing_winner_follows_the_rally_rules(side, in_or_out, winner):
    event = {"type": "landing", "side": side, "call": in_or_out, "distance_m": 1.0, "time": 0.0}

    assert landing_winner(event) == winner


def test_landing_winner_matches_the_detector_call():
    for half in (Player.A, Player.B):
        for is_in in (True, False):
            rally = call(half, is_in)
            assert landing_winner(landing_event(rally, 0.0)) == rally.winner


# ----- Score events -----

def test_score_event_before_the_coin_toss():
    event = score_event(None, "new_game")

    assert event == {
        "type": "score", "cause": "new_game", "waiting_for_toss": True,
        "score": {"A": 0, "B": 0}, "server": None, "serving_side": None,
        "game_over": False, "winner": None, "toss": None, "replay": False,
    }


def test_score_event_after_the_toss_shows_the_toss():
    game = SinglesGame(first_server=Player.B)

    event = score_event(game, "toss", "Tails. Player B serves first.")

    assert event["waiting_for_toss"] is False
    assert event["server"] == "B"
    assert event["serving_side"] == "right"
    assert event["toss"] == "Tails. Player B serves first."


def test_score_event_drops_the_toss_after_the_first_point():
    game = SinglesGame(first_server=Player.B)
    game.record_rally_won_by(Player.B)

    event = score_event(game, "landing", "Tails. Player B serves first.")

    assert event["toss"] is None
    assert event["score"] == {"A": 0, "B": 1}
    assert event["serving_side"] == "left"


def test_score_event_at_game_over():
    game = SinglesGame(first_server=Player.A)
    for _ in range(21):
        game.record_rally_won_by(Player.A)

    event = score_event(game, "landing")

    assert event["game_over"] is True
    assert event["winner"] == "A"
    assert event["score"] == {"A": 21, "B": 0}


# ----- Key events -----

def test_key_event_says_who_sent_it():
    assert key_event("v", "detector") == {"type": "key", "key": "v", "sender": "detector"}


# ----- Encoding -----

def test_encode_and_decode_round_trip():
    event = landing_event(call(Player.B, True), 7.25)

    assert decode(encode(event)) == event


def test_encoded_events_are_json():
    assert json.loads(encode(key_event("a", "game"))) == {"type": "key", "key": "a", "sender": "game"}


@pytest.mark.parametrize("text", ["not json", "[1, 2]", '{"no": "type"}', '{"type": "unknown"}'])
def test_decode_rejects_bad_messages(text):
    with pytest.raises(ValueError):
        decode(text)


def test_decode_rejects_a_landing_with_a_missing_field():
    with pytest.raises(ValueError):
        decode('{"type": "landing", "side": "A", "call": "IN", "time": 1.0}')


# ----- Live game state, saved in Redis -----

def test_no_game_saves_and_restores_as_no_game():
    assert restore_game(game_state(None, None)) == (None, None)


def test_nothing_saved_restores_as_no_game():
    assert restore_game(None) == (None, None)


def test_game_state_restores_score_server_and_toss():
    game = SinglesGame(first_server=Player.B)
    for winner in (Player.A, Player.A, Player.B):
        game.record_rally_won_by(winner)

    restored, toss = restore_game(json.loads(json.dumps(game_state(game, "Tails. Player B serves first."))))

    assert restored.scores == {Player.A: 2, Player.B: 1}
    assert restored.server == Player.B
    assert toss == "Tails. Player B serves first."


def test_restored_game_can_still_undo():
    game = SinglesGame(first_server=Player.A)
    game.record_rally_won_by(Player.B)
    game.record_rally_won_by(Player.B)

    restored, _ = restore_game(json.loads(json.dumps(game_state(game, None))))
    restored.undo_last_point()
    restored.undo_last_point()

    assert restored.scores == {Player.A: 0, Player.B: 0}
    assert restored.server == Player.A


def test_live_score_event_is_not_a_replay():
    assert score_event(SinglesGame(first_server=Player.A), "toss")["replay"] is False


def test_replay_score_event_says_it_is_a_replay():
    event = score_event(SinglesGame(first_server=Player.A), "replay", "Player A serves first.", replay=True)

    assert event["replay"] is True


def test_decode_rejects_a_score_without_the_replay_field():
    event = score_event(None, "new_game")
    del event["replay"]

    with pytest.raises(ValueError):
        decode(encode(event))
