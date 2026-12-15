"""The messages the services send each other through Redis, as JSON.

    landing  detector -> game service   where the shuttle landed
    score    game service -> everyone   the score after every change
    key      either window -> the other a key pressed, so keys work in both windows

Landings go in a Redis stream, which keeps them, so landings made while
the game service restarts are scored when it is back. Scores and keys
are published (pub/sub): only the latest score matters, and it is also
saved.

The game service also keeps the live game in Redis, so a restarted game
service picks up the same score, and the latest score event, for the
detector and for phones that connect later. It also keeps the match
record there (every call, for the match report), and the ID of the last
match saved to the match history.
"""

import json

from badminton_tracker.history.match_record import out_line
from badminton_tracker.referee.coin_toss import toss_message_to_show
from badminton_tracker.referee.rally import rally_winner
from badminton_tracker.rules.singles_game import Player, SinglesGame

LANDINGS = "badminton:landings"  # a stream
SCORES = "badminton:scores"
KEYS = "badminton:keys"
# Sent on KEYS by the detector when its camera window first shows, so the
# scoreboard window can come to the front. Not a game key.
CAMERA_SHOWN = "camera_shown"

GAME_KEY = "badminton:game"
SCORE_KEY = "badminton:score"
MATCH_KEY = "badminton:match"
LAST_MATCH_KEY = "badminton:last_match_id"

REQUIRED_FIELDS = {
    "landing": {"side", "call", "distance_m", "time"},
    "score": {"cause", "waiting_for_toss", "score", "server", "serving_side", "game_over", "winner", "toss",
              "replay"},
    "key": {"key", "sender"},
}


def landing_event(call, time, stop_to_call_s=None, spot_m=None):
    """call is a RallyCall. time is the frame time in seconds.
    stop_to_call_s, from the shuttle stopping to the call, is only for the
    dashboard and is left out if not given. It never changes the score.
    spot_m, the (x, y) court metres where it stopped, is only for the match
    history and report, with the line it went past if OUT. It never changes
    the score either: that comes from side and call."""
    event = {
        "type": "landing",
        "side": call.half.name,
        "call": "IN" if call.is_in else "OUT",
        "distance_m": call.distance_m,
        "time": time,
    }
    if stop_to_call_s is not None:
        event["stop_to_call_s"] = stop_to_call_s
    if spot_m is not None:
        x_m, y_m = (float(value) for value in spot_m)
        event.update(x_m=x_m, y_m=y_m, line="" if call.is_in else out_line(x_m, y_m))
    return event


def landing_winner(event):
    return rally_winner(Player[event["side"]], event["call"] == "IN")


def score_event(game, cause, toss_message=None, replay=False):
    """cause: restore, toss, replay, landing, key, undo or new_game.
    replay is True in a replay, so the scoreboards show the REPLAY label."""
    if game is None:
        return {
            "type": "score", "cause": cause, "waiting_for_toss": True,
            "score": {"A": 0, "B": 0}, "server": None, "serving_side": None,
            "game_over": False, "winner": None, "toss": None, "replay": replay,
        }
    winner = game.winner
    return {
        "type": "score",
        "cause": cause,
        "waiting_for_toss": False,
        "score": {player.name: game.score_for(player) for player in Player},
        "server": game.server.name,
        "serving_side": game.service_court.value,
        "game_over": winner is not None,
        "winner": None if winner is None else winner.name,
        "toss": toss_message_to_show(game, toss_message),
        "replay": replay,
    }


def key_event(key, sender):
    return {"type": "key", "key": key, "sender": sender}


def encode(event):
    return json.dumps(event)


def decode(text):
    """The event as a dict. ValueError if it isn't one we know."""
    event = json.loads(text)  # json.JSONDecodeError is a ValueError
    if not isinstance(event, dict) or event.get("type") not in REQUIRED_FIELDS:
        raise ValueError(f"Not an event: {text}")
    missing = REQUIRED_FIELDS[event["type"]] - event.keys()
    if missing:
        raise ValueError(f"{event['type']} event without {', '.join(sorted(missing))}: {text}")
    return event


def _scores(scores):
    return {player.name: points for player, points in scores.items()}


def _players(scores):
    return {Player[name]: points for name, points in scores.items()}


def game_state(game, toss_message, last_landing=None):
    """The live game for Redis, with its history so undo still works after
    a restart, and the ID of the last landing read from the stream."""
    if game is None:
        return {"game": None, "toss": None, "last_landing": last_landing}
    return {
        "game": {
            "scores": _scores(game.scores),
            "server": game.server.name,
            "history": [{"scores": _scores(scores), "server": server.name} for scores, server in game.history],
        },
        "toss": toss_message,
        "last_landing": last_landing,
    }


def restore_game(state):
    """(game, toss message) from game_state, or (None, None) if there is no game."""
    if state is None or state["game"] is None:
        return None, None
    saved = state["game"]
    game = SinglesGame(first_server=Player[saved["server"]])
    game.scores = _players(saved["scores"])
    game.history = [(_players(point["scores"]), Player[point["server"]]) for point in saved["history"]]
    return game, state["toss"]
