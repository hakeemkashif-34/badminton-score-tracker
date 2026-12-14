"""The lines run_history.py prints, one per match."""

from datetime import datetime

NAMES = {"A": "Player A", "B": "Player B"}


def _when(date):
    try:
        return datetime.strptime(date, "%Y-%m-%dT%H:%M:%S").strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return date


def format_match(match):
    a, b = match["score_a"], match["score_b"]
    if match["winner"]:
        loser_points = b if match["winner"] == "A" else a
        winner_points = a if match["winner"] == "A" else b
        result = f"{NAMES[match['winner']]} won {winner_points} to {loser_points}"
    else:
        result = f"Player A to Player B: {a} to {b}, not finished"
    parts = [_when(match["date"]), result, f"{match['rally_count']} calls"]
    if match["replay"]:
        parts.append("REPLAY")
    if match["recording"]:
        parts.append(match["recording"])
    parts.append(f"id {match['match_id']}")
    return "   ".join(parts)


def format_matches(matches):
    if not matches:
        return ["No matches saved yet."]
    return [format_match(match) for match in matches]
