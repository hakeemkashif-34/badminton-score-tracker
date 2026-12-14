"""The numbers in the match report, worked out from the match record.

Who hit the shot that decided a rally, from the call:

    IN on Player B's half    Player A's shot landed IN: A wins
    OUT nearest B's half     Player A hit OUT: B wins

So for a landing, the player who hit it is the one whose half it was NOT on.
"""

PLAYERS = ("A", "B")


def _other(player):
    return "B" if player == "A" else "A"


def _player_stats():
    return {"points": 0, "won_by_landing_in": 0, "won_by_opponent_out": 0, "lost_by_hitting_out": 0,
            "won_by_key": 0, "out_lines": {}}


def longest_run(rallies):
    """The most points in a row by one player. A tie goes to whoever got there first."""
    best = {"player": "", "points": 0}
    current, length = "", 0
    for rally in rallies:
        length = length + 1 if rally["winner"] == current else 1
        current = rally["winner"]
        if length > best["points"]:
            best = {"player": current, "points": length}
    return best


def match_stats(match):
    rallies = match["rallies"]
    players = {player: _player_stats() for player in PLAYERS}
    landings = []
    for rally in rallies:
        winner = rally["winner"]
        players[winner]["points"] += 1
        if rally["source"] != "landing":
            players[winner]["won_by_key"] += 1
            continue
        hitter = _other(rally["side"])
        if rally["call"] == "IN":
            players[winner]["won_by_landing_in"] += 1
        else:
            players[winner]["won_by_opponent_out"] += 1
            players[hitter]["lost_by_hitting_out"] += 1
            line = rally["line"] or "unknown line"
            players[hitter]["out_lines"][line] = players[hitter]["out_lines"].get(line, 0) + 1
        if rally["has_spot"]:
            landings.append({"x_m": rally["x_m"], "y_m": rally["y_m"], "call": rally["call"], "side": rally["side"]})
    return {
        "date": match["date"],
        "replay": match["replay"],
        "score": {"A": match["score_a"], "B": match["score_b"]},
        "winner": match["winner"],
        "rallies": len(rallies),
        "players": players,
        "longest_run": longest_run(rallies),
        "landings": landings,
    }
