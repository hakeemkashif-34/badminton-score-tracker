"""A short summary of the game in plain words, written by Claude from the stats only.

Claude gets the stats and nothing else, and not the final score: the
report never shows it. A summary is thrown away, and the plain summary
used instead, if it has:

    a number that isn't in what Claude was given (a made-up number)
    a score, like "4 all", "3-0" or "4 to 3"
    more than 3 numbers (a list of numbers, not plain words)
"""

import json
import re

NAMES = {"A": "Player A", "B": "Player B"}
MOST_NUMBERS = 3

SYSTEM = (
    "You write a short summary of one singles badminton game for the two players, in plain words. "
    "Use only the facts you are given. Do not add anything that isn't in them: "
    "no shot types, no tactics, no feelings, no reasons. "
    "Never give the score, and don't list numbers: describe how the game went in words. "
    "Only use a number for points in a row or points lost by hitting OUT, and write it as digits. "
    "Write 2 to 4 short sentences in plain Canadian English. "
    "Say whether it was close or one-sided (margin), and whether it was finished. "
    "If there are turning_points, say what changed the game, for example "
    "'Player B won 5 points in a row late in the game to take the lead'. "
    "Mention anything that stands out, like a player losing a lot of points by hitting OUT. "
    "Players are Player A and Player B. "
    "margin: how far apart the players were at the end (level, close, comfortable or one-sided). "
    "leader: who was ahead at the end, empty if level. "
    "won_by_landing_in: points the player won because their shot landed IN. "
    "won_by_opponent_out: points won because the other player hit OUT. "
    "lost_by_hitting_out: points the player lost by hitting OUT, and out_lines says which line those went past. "
    "won_by_key: points given by pressing a key, not by a call. "
    "longest_run: the player's most points in a row. "
    "turning_points: runs of 3 or more points in a row, when in the game they came, and what they did."
)

SCHEMA = {
    "type": "object",
    "properties": {"summary": {"type": "string"}},
    "required": ["summary"],
    "additionalProperties": False,
}

SCORE = re.compile(r"\d+\s*(?:-|–|to)\s*\d+|\d+\s+all\b", re.IGNORECASE)
PLAYER_FACTS = ("won_by_landing_in", "won_by_opponent_out", "lost_by_hitting_out", "out_lines",
                "won_by_key", "longest_run")
WHEN = {"early": "early on", "middle": "in the middle of the game", "late": "late in the game"}
TO = {"took the lead": "take the lead", "pulled level": "pull level",
      "pulled further ahead": "pull further ahead", "cut the gap": "cut the gap"}


def margin(stats):
    gap = abs(stats["score"]["A"] - stats["score"]["B"])
    if gap == 0:
        return "level"
    if gap <= 3:
        return "close"
    return "comfortable" if gap <= 7 else "one-sided"


def leader(stats):
    a, b = stats["score"]["A"], stats["score"]["B"]
    return "" if a == b else NAMES["A" if a > b else "B"]


def facts(stats):
    """What Claude is given: no score, no rally count and no dots for the court map."""
    return {
        "finished": bool(stats["winner"]),
        "winner": NAMES.get(stats["winner"], ""),
        "leader": leader(stats),
        "margin": margin(stats),
        "replay": stats["replay"],
        "players": {NAMES[player]: {key: stats["players"][player][key] for key in PLAYER_FACTS}
                    for player in NAMES},
        "turning_points": [{**point, "player": NAMES[point["player"]]} for point in stats["turning_points"]],
    }


def _numbers(value):
    if isinstance(value, bool):
        return set()
    if isinstance(value, (int, float)):
        return {float(value)}
    if isinstance(value, dict):
        return set().union(*(_numbers(item) for item in value.values())) if value else set()
    if isinstance(value, (list, tuple)):
        return set().union(*(_numbers(item) for item in value)) if value else set()
    return set()


def only_uses_the_stats(text, stats):
    found = [float(number) for number in re.findall(r"\d+(?:\.\d+)?", text)]
    return (set(found) <= _numbers(facts(stats))
            and len(found) <= MOST_NUMBERS
            and not SCORE.search(text))


def _result(stats):
    name, how_far = leader(stats), margin(stats)
    if stats["winner"]:
        return {"close": f"{name} won a close game.", "comfortable": f"{name} won comfortably.",
                "one-sided": f"{name} won a one-sided game."}[how_far]
    if how_far == "level":
        return "The game wasn't finished, and it was level when it stopped."
    ahead = {"close": "just ahead", "comfortable": "comfortably ahead", "one-sided": "well ahead"}[how_far]
    return f"The game wasn't finished. {name} was {ahead} when it stopped."


def _turning_point(stats):
    points = stats["turning_points"]
    if not points:
        return ""
    biggest = max(points, key=lambda point: point["points"])  # the first one on a tie
    return (f" The key moment came {WHEN[biggest['part']]}, when {NAMES[biggest['player']]} "
            f"won {biggest['points']} points in a row to {TO[biggest['effect']]}.")


def _out_shots(stats):
    """Only when one player lost a lot more points by hitting OUT than the other."""
    lost = {player: stats["players"][player]["lost_by_hitting_out"] for player in NAMES}
    player = max(NAMES, key=lambda name: lost[name])
    other = "B" if player == "A" else "A"
    if lost[player] < 3 or lost[player] < 2 * lost[other]:
        return ""
    text = f" {NAMES[player]} lost {lost[player]} points by hitting OUT"
    lines = stats["players"][player]["out_lines"]
    line, count = max(lines.items(), key=lambda item: item[1]) if lines else ("", 0)
    if count == lost[player] and line != "unknown line":
        return f"{text}, all past the {line}."
    if count * 2 > lost[player] and line != "unknown line":
        return f"{text}, most of them past the {line}."
    return f"{text}."


def plain_summary(stats):
    """The summary without Claude, in the same plain words."""
    return _result(stats) + _turning_point(stats) + _out_shots(stats)


def summarize(stats, claude):
    """(summary, whether Claude wrote it). claude is a ClaudeJSON, or None without a key."""
    if claude is None:
        return plain_summary(stats), False
    prompt = "Write the summary from these facts:\n" + json.dumps(facts(stats), indent=2)
    try:
        text = claude.ask_json(SYSTEM, prompt, SCHEMA)["summary"].strip()
    except Exception as error:  # no internet, a bad key, a refusal...
        print(f"No AI summary: {error}")
        return plain_summary(stats), False
    if not text or not only_uses_the_stats(text, stats):
        print("The AI summary gave the score or something that isn't in the stats, so the plain summary is used.")
        return plain_summary(stats), False
    return text, True
