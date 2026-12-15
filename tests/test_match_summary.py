"""The short summary of a game, in plain words, written by Claude from the stats only.

A fake Claude stands in for the API, so these tests need no key and no
internet. Claude isn't given the final score, and the report never shows
it. If the summary has a number that isn't in what Claude was given, a
score, or a list of numbers, it is thrown away and the plain summary is
used instead.
"""

import json
import re

from badminton_tracker.report.stats import match_stats
from badminton_tracker.report.summary import plain_summary, summarize
from test_match_stats import GAME, match, rally, winners

SCORE = re.compile(r"\d+\s*(?:-|–|to)\s*\d+|\d+\s+all\b")


class FakeClaude:
    def __init__(self, summary=None, error=None):
        self.summary = summary
        self.error = error
        self.prompts = []

    def ask_json(self, system, prompt, schema):
        self.prompts.append((system, prompt, schema))
        if self.error is not None:
            raise self.error
        return {"summary": self.summary}


def test_summary_from_claude_is_used_when_it_only_uses_the_stats():
    claude = FakeClaude("Player B came from behind with 4 points in a row, but the game wasn't finished.")

    text, from_ai = summarize(match_stats(GAME), claude)

    assert from_ai is True
    assert text == "Player B came from behind with 4 points in a row, but the game wasn't finished."


def test_claude_gets_the_stats_but_not_the_score():
    claude = FakeClaude("It was level when it stopped.")
    stats = match_stats(GAME)

    summarize(stats, claude)

    system, prompt, schema = claude.prompts[0]
    sent = json.loads(prompt[prompt.index("{"):])
    assert "score" not in sent
    assert "rallies" not in sent
    assert "landings" not in sent  # the dots are for the map, not the summary
    assert sent["finished"] is False
    assert sent["leader"] == ""  # level
    assert sent["margin"] == "level"
    assert sent["players"]["Player B"]["longest_run"] == 4
    assert sent["players"]["Player A"]["lost_by_hitting_out"] == 2
    assert "points" not in sent["players"]["Player A"]  # that's the score
    assert sent["turning_points"][1]["effect"] == "took the lead"
    assert "only" in system.lower()
    assert "plain words" in system.lower()
    assert schema["required"] == ["summary"]


def test_a_summary_with_a_made_up_number_is_replaced():
    claude = FakeClaude("Player A won 7 points in a row.")  # 7 isn't in the stats

    text, from_ai = summarize(match_stats(GAME), claude)

    assert from_ai is False
    assert text == plain_summary(match_stats(GAME))


def test_a_summary_that_gives_the_score_is_replaced():
    for score in ("They finished 4 all.", "Player A led 3-0 early on.", "Player B was ahead 4 to 3."):
        text, from_ai = summarize(match_stats(GAME), FakeClaude(score))

        assert from_ai is False, score


def test_a_list_of_numbers_is_replaced():
    claude = FakeClaude("Player A: 2 IN, 2 OUT, 3 in a row. Player B: 1 IN, 4 in a row.")

    text, from_ai = summarize(match_stats(GAME), claude)

    assert from_ai is False


def test_no_claude_gives_the_plain_summary():
    text, from_ai = summarize(match_stats(GAME), None)

    assert from_ai is False
    assert text == plain_summary(match_stats(GAME))


def test_a_claude_error_gives_the_plain_summary():
    text, from_ai = summarize(match_stats(GAME), FakeClaude(error=RuntimeError("no internet")))

    assert from_ai is False
    assert text == plain_summary(match_stats(GAME))


def test_plain_summary_of_an_unfinished_level_game():
    text = plain_summary(match_stats(GAME))

    assert "wasn't finished" in text
    assert "level" in text
    assert "Player B" in text and "4 points in a row" in text
    assert not SCORE.search(text)


def test_plain_summary_of_a_close_game():
    stats = match_stats(match(winners("AB" * 19 + "AA"), winner="A"))  # 21 to 19

    text = plain_summary(stats)

    assert text.startswith("Player A won a close game.")
    assert "21" not in text and "19" not in text


def test_plain_summary_of_a_one_sided_game_names_the_turning_point():
    stats = match_stats(match(winners("A" * 10 + "B" * 5 + "A" * 11), winner="A"))  # 21 to 5

    text = plain_summary(stats)

    assert text.startswith("Player A won a one-sided game.")
    assert "11 points in a row" in text
    assert "21" not in text and not SCORE.search(text)


def test_plain_summary_points_out_a_lot_of_out_shots():
    # Player B hit OUT past the back line 4 times: each landed nearest A's half.
    rallies = [rally(n, "A", "OUT", "A", -0.3, 2.0, "back line") for n in range(1, 5)]
    rallies += [rally(n, "B", "IN", "A", 3.0, 3.0) for n in range(5, 7)]

    text = plain_summary(match_stats(match(rallies)))

    assert "Player B lost 4 points by hitting OUT" in text
    assert "back line" in text


def test_plain_summary_only_uses_the_stats():
    for stats in (match_stats(GAME), match_stats(match(winners("A" * 10 + "B" * 5 + "A" * 11), winner="A"))):
        text, from_ai = summarize(stats, FakeClaude(plain_summary(stats)))

        assert from_ai is True  # it passes the same check as Claude's
