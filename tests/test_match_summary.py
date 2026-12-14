"""The short AI summary of a game, written by Claude from the stats only.

A fake Claude stands in for the API, so these tests need no key and no
internet. If the summary has any number that isn't in the stats, it is
thrown away and a plain summary is used instead.
"""

import json

from badminton_tracker.report.stats import match_stats
from badminton_tracker.report.summary import plain_summary, summarize
from test_match_stats import GAME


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
    claude = FakeClaude("Player A and Player B finished 4 all. Player B had the longest run, 4 points in a row.")

    text, from_ai = summarize(match_stats(GAME), claude)

    assert from_ai is True
    assert text.startswith("Player A and Player B finished 4 all.")


def test_claude_only_gets_the_stats():
    claude = FakeClaude("Level at 4.")
    stats = match_stats(GAME)

    summarize(stats, claude)

    system, prompt, schema = claude.prompts[0]
    sent = json.loads(prompt[prompt.index("{"):])
    assert sent["players"] == stats["players"]
    assert sent["longest_run"] == stats["longest_run"]
    assert "landings" not in sent  # the dots are for the map, not the summary
    assert "only" in system.lower()
    assert schema["required"] == ["summary"]


def test_a_summary_with_a_made_up_number_is_replaced():
    claude = FakeClaude("Player A won 7 points in a row.")  # 7 isn't in the stats

    text, from_ai = summarize(match_stats(GAME), claude)

    assert from_ai is False
    assert text == plain_summary(match_stats(GAME))


def test_no_claude_gives_the_plain_summary():
    text, from_ai = summarize(match_stats(GAME), None)

    assert from_ai is False
    assert text == plain_summary(match_stats(GAME))


def test_a_claude_error_gives_the_plain_summary():
    text, from_ai = summarize(match_stats(GAME), FakeClaude(error=RuntimeError("no internet")))

    assert from_ai is False
    assert text == plain_summary(match_stats(GAME))


def test_plain_summary_says_the_score_and_the_longest_run():
    text = plain_summary(match_stats(GAME))

    assert "4" in text
    assert "Player A" in text
    assert "4 points in a row" in text
