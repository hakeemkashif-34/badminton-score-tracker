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
            "won_by_key": 0, "out_lines": {}, "longest_run": 0}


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


def runs(rallies):
    """Every run of points in a row: (player, first rally index, length)."""
    found = []
    for index, rally in enumerate(rallies):
        if found and found[-1][0] == rally["winner"] and found[-1][1] + found[-1][2] == index:
            player, start, length = found[-1]
            found[-1] = (player, start, length + 1)
        else:
            found.append((rally["winner"], index, 1))
    return found


def _part(start, length, total):
    """Where the middle of the run falls: the first, middle or last third."""
    middle = (start + start + length) / 2 / total
    if middle < 1 / 3:
        return "early"
    return "middle" if middle < 2 / 3 else "late"


def _effect(lead_before, lead_after):
    """What a run did, from the player's lead before and after it."""
    if lead_after == 0:
        return "pulled level"
    if lead_before <= 0 < lead_after:
        return "took the lead"
    if lead_before > 0:
        return "pulled further ahead"
    return "cut the gap"


def turning_points(rallies, shortest=3):
    """Runs of 3 or more points in a row, with when they came and what they did."""
    points = {"A": 0, "B": 0}
    found = []
    for player, start, length in runs(rallies):
        lead_before = points[player] - points[_other(player)]
        points[player] += length
        if length >= shortest:
            found.append({"player": player, "points": length, "part": _part(start, length, len(rallies)),
                          "effect": _effect(lead_before, lead_before + length)})
    return found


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
    for player, _start, length in runs(rallies):
        players[player]["longest_run"] = max(players[player]["longest_run"], length)
    return {
        "date": match["date"],
        "replay": match["replay"],
        "score": {"A": match["score_a"], "B": match["score_b"]},
        "winner": match["winner"],
        "rallies": len(rallies),
        "players": players,
        "longest_run": longest_run(rallies),
        "turning_points": turning_points(rallies),
        "landings": landings,
    }
