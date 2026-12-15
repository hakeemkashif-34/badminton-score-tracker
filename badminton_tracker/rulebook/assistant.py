"""The rulebook assistant: retrieval, then Claude answers from what was retrieved.

1. Find the chunks of the rulebook closest to the question (index.py).
2. Send only those chunks and the question to Claude, which must answer
   from them alone and name the laws it used.
3. Check the reply: if Claude says the chunks don't cover it, or names a
   law that isn't in them, or names none, the answer is "the rulebook
   doesn't cover this" instead of a guess.

The phone shows a short Answer and a Why. The law numbers are only for the
check above and the terminal, so they are taken out of what the phone shows.
"""

import re
from dataclasses import dataclass, field

NOT_IN_RULEBOOK = "The rulebook doesn't cover this, so I can't give you a ruling."
NO_KEY_MESSAGE = ("No Claude API key. Put ANTHROPIC_API_KEY=... in the .env file in the project folder, "
                  "or export ANTHROPIC_API_KEY, then try again.")
EMPTY_QUESTION = "Type a question about the rules."

SYSTEM = (
    "You answer questions about the BWF Laws of Badminton for players during a singles game. "
    "Answer using only the rulebook excerpts in the message. Do not use anything else you know. "
    "If the excerpts don't answer the question, set found to false and don't guess. "
    "If they do, write in plain Canadian English: "
    "answer is a short, direct ruling, for example 'Fault. The other player wins the rally.' "
    "why is 1 or 2 short sentences that explain it. "
    "Don't put law numbers in answer or why. "
    "List every law number you used in laws, exactly as written in the excerpts."
)

SCHEMA = {
    "type": "object",
    "properties": {
        "found": {"type": "boolean"},
        "answer": {"type": "string"},
        "why": {"type": "string"},
        "laws": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["found", "answer", "why", "laws"],
    "additionalProperties": False,
}


@dataclass
class Answer:
    found: bool
    answer: str
    laws: list = field(default_factory=list)
    why: str = ""


def not_found(text=NOT_IN_RULEBOOK):
    return Answer(False, text, [])


# "(Law 13.4.1)", "(see Laws 13.4 and 13.5)", "under Law 13.4.1"
LAW_IN_BRACKETS = re.compile(r"\s*\((?:see\s+)?laws?\s+[^)]*\)", re.IGNORECASE)
LAW_IN_TEXT = re.compile(r"\s*\b(?:under|in|by|per|see)?\s*\blaws?\s+\d+(?:\.\d+)*"
                         r"(?:\s*(?:,|and)\s*\d+(?:\.\d+)*)*", re.IGNORECASE)


def without_law_numbers(text):
    text = LAW_IN_TEXT.sub("", LAW_IN_BRACKETS.sub("", text))
    return re.sub(r"\s+([.,;:!?])", r"\1", re.sub(r"\s{2,}", " ", text)).strip()


def excerpts(results):
    return "\n\n".join(f"[{_where(chunk)}]\n{chunk.text}" for chunk, _score in results)


def _where(chunk):
    law = f"Law {chunk.law}" if chunk.law[:1].isdigit() else (chunk.law or "Introduction")
    return f"Law {chunk.law}, page {chunk.page}" if law.startswith("Law ") else f"Law section {law}, page {chunk.page}"


def _top_law(law):
    """13.4.1 -> 13. 'Law 13' -> 13."""
    law = law.strip().removeprefix("Law").strip()
    return law.split(".")[0].strip()


class RulesAssistant:
    def __init__(self, index, embedder, claude, k=6):
        """claude is a ClaudeJSON, or None when there's no API key."""
        self.index = index
        self.embedder = embedder
        self.claude = claude
        self.k = k

    def ask(self, question):
        question = (question or "").strip()
        if not question:
            return not_found(EMPTY_QUESTION)
        if self.claude is None:
            return not_found(NO_KEY_MESSAGE)
        results = self.index.search(question, self.embedder, self.k)
        prompt = f"Rulebook excerpts:\n\n{excerpts(results)}\n\nQuestion: {question}"
        try:
            reply = self.claude.ask_json(SYSTEM, prompt, SCHEMA)
        except Exception as error:  # no internet, a bad key, a refusal...
            return not_found(f"Couldn't ask Claude: {error}")
        return self.checked(reply, results)

    def checked(self, reply, results):
        laws = [str(law).strip() for law in reply.get("laws", []) if str(law).strip()]
        answer = str(reply.get("answer", "")).strip()
        retrieved = {chunk.law for chunk, _score in results}
        if not reply.get("found") or not laws or not answer:
            return not_found()
        if any(_top_law(law) not in retrieved for law in laws):
            return not_found()  # a law it wasn't given: a guess
        laws = [law.removeprefix("Law").strip() for law in laws]
        why = without_law_numbers(str(reply.get("why", "")))
        return Answer(True, without_law_numbers(answer), laws, why)
