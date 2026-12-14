"""A short summary of the game, written by Claude from the stats only.

Claude gets the stats and nothing else. A summary with any number that
isn't in the stats is thrown away and the plain summary is used instead,
so a made-up number never reaches the phone.
"""

import json
import re

NAMES = {"A": "Player A", "B": "Player B"}

SYSTEM = (
    "You write a short summary of one singles badminton game for the players. "
    "Use only the facts in the stats you are given. Do not add anything that isn't in the stats: "
    "no shot types, no tactics, no feelings, no reasons. "
    "Write numbers as digits. Write 2 to 4 short sentences in plain Canadian English. "
    "Players are Player A and Player B. "
    "won_by_landing_in: points the player won because their shot landed IN. "
    "won_by_opponent_out: points won because the other player hit OUT. "
    "lost_by_hitting_out: points the player lost by hitting OUT, and out_lines says which line those went past. "
    "won_by_key: points given by pressing a key, not by a call. "
    "longest_run: the most points in a row by one player."
)

SCHEMA = {
    "type": "object",
    "properties": {"summary": {"type": "string"}},
    "required": ["summary"],
    "additionalProperties": False,
}


def facts(stats):
    """What Claude is given: the stats without the dots for the court map."""
    return {key: value for key, value in stats.items() if key not in ("landings", "date")}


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
    allowed = _numbers(facts(stats))
    found = {float(number) for number in re.findall(r"\d+(?:\.\d+)?", text)}
    return found <= allowed


def plain_summary(stats):
    """The summary without Claude."""
    a, b = stats["score"]["A"], stats["score"]["B"]
    if stats["winner"]:
        winner = stats["winner"]
        loser = "B" if winner == "A" else "A"
        text = f"{NAMES[winner]} won {stats['score'][winner]} to {stats['score'][loser]}."
    elif a == b:
        text = f"The game stopped at {a} all."
    else:
        text = f"The game stopped at Player A {a}, Player B {b}."
    run = stats["longest_run"]
    if run["points"] > 1:
        text += f" {NAMES[run['player']]} had the longest run: {run['points']} points in a row."
    outs = {player: stats["players"][player]["lost_by_hitting_out"] for player in NAMES}
    if any(outs.values()):
        text += f" OUT shots: Player A {outs['A']}, Player B {outs['B']}."
    return text


def summarize(stats, claude):
    """(summary, whether Claude wrote it). claude is a ClaudeJSON, or None without a key."""
    if claude is None:
        return plain_summary(stats), False
    prompt = "Write the summary from these stats:\n" + json.dumps(facts(stats), indent=2)
    try:
        text = claude.ask_json(SYSTEM, prompt, SCHEMA)["summary"].strip()
    except Exception as error:  # no internet, a bad key, a refusal...
        print(f"No AI summary: {error}")
        return plain_summary(stats), False
    if not text or not only_uses_the_stats(text, stats):
        print("The AI summary had something that isn't in the stats, so the plain summary is used.")
        return plain_summary(stats), False
    return text, True
