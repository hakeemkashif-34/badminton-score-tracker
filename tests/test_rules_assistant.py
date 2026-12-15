"""The rulebook assistant: finds the closest chunks of the rulebook and asks
Claude to answer from those chunks only, naming the law it used. If the
rulebook doesn't cover it, it says so instead of guessing.

The phone shows the answer in sections: a short Answer and a Why. The law
numbers are checked, but kept out of the text the phone shows.

A fake Claude and a fake embedder stand in, so no key, model or internet
is needed.
"""

from badminton_tracker.rulebook.assistant import NO_KEY_MESSAGE, NOT_IN_RULEBOOK, RulesAssistant
from badminton_tracker.rulebook.chunks import chunk_pages
from badminton_tracker.rulebook.index import RulebookIndex
from rulebook_helpers import PAGES, FakeEmbedder

NET_QUESTION = "I smashed, then my racket hit the net. Is it my point?"


class FakeClaude:
    def __init__(self, reply=None, error=None):
        self.reply = reply
        self.error = error
        self.prompts = []

    def ask_json(self, system, prompt, schema):
        self.prompts.append((system, prompt, schema))
        if self.error is not None:
            raise self.error
        return self.reply


def assistant(reply=None, k=2, error=None):
    embedder = FakeEmbedder()
    claude = FakeClaude(reply, error)
    index = RulebookIndex.build(chunk_pages(PAGES), embedder)
    return RulesAssistant(index, embedder, claude, k=k), claude


def test_answer_has_a_short_answer_and_a_why():
    rules, claude = assistant({"found": True, "laws": ["13.4.1"],
                               "answer": "Fault. The other player wins the rally.",
                               "why": "Your racket touched the net while the shuttle was in play."})

    answer = rules.ask(NET_QUESTION)

    assert answer.found is True
    assert answer.answer == "Fault. The other player wins the rally."
    assert answer.why == "Your racket touched the net while the shuttle was in play."
    assert answer.laws == ["13.4.1"]  # still checked, and shown in the terminal


def test_claude_only_sees_the_closest_chunks():
    rules, claude = assistant({"found": True, "laws": ["13.4.1"], "answer": "Fault.", "why": "A fault."}, k=2)

    rules.ask(NET_QUESTION)

    system, prompt, schema = claude.prompts[0]
    assert NET_QUESTION in prompt
    assert "13.4.1 touches the net" in prompt
    assert prompt.count("[Law ") == 2  # only the 2 closest chunks
    assert "only" in system.lower()
    assert set(schema["required"]) == {"found", "answer", "why", "laws"}
    assert "why" in system.lower()


def test_law_numbers_are_taken_out_of_the_answer_and_the_why():
    rules, claude = assistant({"found": True, "laws": ["13.4.1"],
                               "answer": "Fault (Law 13.4.1). The other player wins the rally.",
                               "why": "Touching the net with your racket is a fault under Law 13.4.1."})

    answer = rules.ask(NET_QUESTION)

    assert answer.found is True
    assert answer.answer == "Fault. The other player wins the rally."
    assert answer.why == "Touching the net with your racket is a fault."
    assert "13" not in answer.answer + answer.why


def test_an_answer_without_a_why_still_works():
    rules, claude = assistant({"found": True, "laws": ["13.4.1"], "answer": "Fault.", "why": ""})

    answer = rules.ask(NET_QUESTION)

    assert answer.found is True
    assert answer.answer == "Fault."
    assert answer.why == ""


def test_not_in_the_rulebook_says_so():
    rules, claude = assistant({"found": False, "laws": [], "answer": "Maybe."})

    answer = rules.ask("What brand of shuttle is the best?")

    assert answer.found is False
    assert answer.answer == NOT_IN_RULEBOOK
    assert answer.why == ""
    assert answer.laws == []


def test_a_law_that_isnt_in_the_chunks_is_treated_as_a_guess():
    rules, claude = assistant({"found": True, "laws": ["17.2"], "answer": "Law 17.2 says so."})

    answer = rules.ask(NET_QUESTION)

    assert answer.found is False
    assert answer.answer == NOT_IN_RULEBOOK


def test_an_answer_with_no_law_is_treated_as_a_guess():
    rules, claude = assistant({"found": True, "laws": [], "answer": "Yes, your point."})

    assert rules.ask(NET_QUESTION).found is False


def test_without_an_api_key_it_says_how_to_set_one():
    embedder = FakeEmbedder()
    rules = RulesAssistant(RulebookIndex.build(chunk_pages(PAGES), embedder), embedder, None)

    answer = rules.ask(NET_QUESTION)

    assert answer.found is False
    assert answer.answer == NO_KEY_MESSAGE
    assert "ANTHROPIC_API_KEY" in NO_KEY_MESSAGE


def test_a_claude_error_is_reported_not_guessed():
    rules, claude = assistant(error=RuntimeError("no internet"))

    answer = rules.ask(NET_QUESTION)

    assert answer.found is False
    assert "no internet" in answer.answer


def test_an_empty_question_is_not_sent():
    rules, claude = assistant({"found": True, "laws": ["13"], "answer": "x"})

    answer = rules.ask("   ")

    assert answer.found is False
    assert claude.prompts == []
