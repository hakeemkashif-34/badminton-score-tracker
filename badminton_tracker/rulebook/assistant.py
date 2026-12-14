"""The rulebook assistant: retrieval, then Claude answers from what was retrieved.

1. Find the chunks of the rulebook closest to the question (index.py).
2. Send only those chunks and the question to Claude, which must answer
   from them alone and name the laws it used.
3. Check the reply: if Claude says the chunks don't cover it, or names a
   law that isn't in them, or names none, the answer is "the rulebook
   doesn't cover this" instead of a guess.
"""

from dataclasses import dataclass, field

NOT_IN_RULEBOOK = "The rulebook doesn't cover this, so I can't give you a ruling."
NO_KEY_MESSAGE = ("No Claude API key. Put ANTHROPIC_API_KEY=... in the .env file in the project folder, "
                  "or export ANTHROPIC_API_KEY, then try again.")
EMPTY_QUESTION = "Type a question about the rules."

SYSTEM = (
    "You answer questions about the BWF Laws of Badminton for players during a singles game. "
    "Answer using only the rulebook excerpts in the message. Do not use anything else you know. "
    "If the excerpts don't answer the question, set found to false and don't guess. "
    "If they do, answer in 1 to 3 short sentences in plain Canadian English, say who gets the point "
    "or what happens if the question asks, and put the most specific law number you used in brackets, "
    "for example (Law 13.4.1). List every law number you used in laws, exactly as written in the excerpts."
)

SCHEMA = {
    "type": "object",
    "properties": {
        "found": {"type": "boolean"},
        "answer": {"type": "string"},
        "laws": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["found", "answer", "laws"],
    "additionalProperties": False,
}


@dataclass
class Answer:
    found: bool
    answer: str
    laws: list = field(default_factory=list)


def not_found(text=NOT_IN_RULEBOOK):
    return Answer(False, text, [])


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
        if not any(law in answer for law in laws):
            answer = f"{answer} (Law {', '.join(laws)})"
        return Answer(True, answer, laws)
