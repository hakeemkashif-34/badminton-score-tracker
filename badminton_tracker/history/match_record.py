"""The match record: every call of the game in order, with who won the rally.

The game service keeps it as the game goes and saves it in Redis after
every change, then saves it to the match history when the game ends with
Esc. It is a plain dict, in the same shape as the Match message in
proto/match.proto, so the Go scoreboard can read it straight from Redis.

    {"match_id": "", "date": "2026-12-12T21:53:57", "replay": False, "first_server": "A",
     "score_a": 3, "score_b": 1, "winner": "", "game_over": False, "recording": "",
     "rallies": [{"number": 1, "winner": "A", "source": "landing", "call": "IN", "side": "B",
                  "has_spot": True, "x_m": 9.2, "y_m": 2.1, "line": ""}, ...]}

It never changes the score: it only writes down what the rules engine decided.
"""

from badminton_tracker.court.geometry import COURT_LENGTH_M, COURT_WIDTH_M, ON_LINE_TOLERANCE_M


def out_line(x_m, y_m):
    """The line a spot outside the court went past, as seen from the camera.

    The back lines are the 2 ends of the court (x), the far sideline is the
    one away from the camera (y = 0) and the near sideline the one next to
    it. A corner went past 2 lines. Inside or on a line: ""."""
    t = ON_LINE_TOLERANCE_M
    lines = []
    if x_m < -t or x_m > COURT_LENGTH_M + t:
        lines.append("back line")
    if y_m < -t:
        lines.append("far sideline")
    elif y_m > COURT_WIDTH_M + t:
        lines.append("near sideline")
    return " and ".join(lines)


def new_match(first_server, replay, date):
    """An empty record for a game that just started. date is a datetime."""
    return {
        "match_id": "", "date": date.strftime("%Y-%m-%dT%H:%M:%S"), "replay": replay,
        "first_server": first_server.name, "score_a": 0, "score_b": 0, "winner": "", "game_over": False,
        "rallies": [], "recording": "",
    }


def rally_from(number, winner, landing=None):
    """One point: from a landing event, or from a key (landing is None)."""
    rally = {"number": number, "winner": winner.name, "source": "key", "call": "", "side": "",
             "has_spot": False, "x_m": 0.0, "y_m": 0.0, "line": ""}
    if landing is not None:
        rally.update(source="landing", call=landing["call"], side=landing["side"])
        if "x_m" in landing and "y_m" in landing:
            rally.update(has_spot=True, x_m=float(landing["x_m"]), y_m=float(landing["y_m"]),
                         line=landing.get("line", ""))
    return rally


def with_score(match, game):
    """The record with the game's current score and winner."""
    from badminton_tracker.rules.singles_game import Player

    winner = game.winner
    return dict(match, score_a=game.score_for(Player.A), score_b=game.score_for(Player.B),
                winner="" if winner is None else winner.name, game_over=winner is not None)
