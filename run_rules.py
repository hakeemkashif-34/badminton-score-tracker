"""Ask the rulebook a question from the terminal:

    python run_rules.py "I smashed, then my racket hit the net. Is it my point?"

Answers only from the BWF Laws of Badminton PDF in rules/, quoting the law
it used, or says the rulebook doesn't cover it. Needs ANTHROPIC_API_KEY
(exported, or in the .env file). The index is made the first time.
"""

import argparse
import sys

from badminton_tracker.claude_api import claude_from_env, load_env_file
from badminton_tracker.rulebook.assistant import NO_KEY_MESSAGE, RulesAssistant
from badminton_tracker.rulebook.index import RULES_FOLDER, RulebookNotFound, find_rulebook, index_for


def main():
    parser = argparse.ArgumentParser(description="Ask the rulebook a question")
    parser.add_argument("question", nargs="+", help="your question, in quotes")
    args = parser.parse_args()
    question = " ".join(args.question)

    load_env_file()
    claude = claude_from_env()
    if claude is None:
        sys.exit(NO_KEY_MESSAGE)
    from badminton_tracker.rulebook.embedder import LocalEmbedder

    try:
        find_rulebook(RULES_FOLDER)  # before downloading the model
        embedder = LocalEmbedder()
        index = index_for(RULES_FOLDER, embedder)
    except RulebookNotFound as error:
        sys.exit(str(error))
    answer = RulesAssistant(index, embedder, claude).ask(question)
    print(f"Answer: {answer.answer}")
    if answer.why:
        print(f"Why: {answer.why}")
    if answer.found:
        print(f"Laws used: {', '.join(answer.laws)}")


if __name__ == "__main__":
    main()
