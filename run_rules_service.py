"""The rules service, for the phone's "Ask the rules" box and the match report.
python run_game.py starts it in Docker (or Kubernetes with --k8s):

    python run_rules_service.py [--port 50052]

Reads the rulebook PDF in rules/ and makes the index the first time.
Claude needs ANTHROPIC_API_KEY. Without it, questions say how to set it,
and the report has a plain summary.
"""

import argparse
import signal

from badminton_tracker.claude_api import claude_from_env, load_env_file
from badminton_tracker.rulebook.index import RULES_FOLDER, RulebookNotFound, find_rulebook, index_for
from badminton_tracker.services.output import print_line_by_line
from badminton_tracker.services.rules_service import DEFAULT_PORT, RulesService, serve

print_line_by_line()


def make_assistant(claude):
    """(RulesAssistant or None, why there isn't one)."""
    from badminton_tracker.rulebook.assistant import RulesAssistant
    from badminton_tracker.rulebook.embedder import LocalEmbedder

    try:
        find_rulebook(RULES_FOLDER)  # before downloading the model
        embedder = LocalEmbedder()
        return RulesAssistant(index_for(RULES_FOLDER, embedder), embedder, claude), ""
    except RulebookNotFound as error:
        return None, str(error)
    except Exception as error:  # the model couldn't download, a broken PDF...
        return None, f"The rulebook couldn't be loaded: {error}"


def main():
    parser = argparse.ArgumentParser(description="The rules service (gRPC)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    args = parser.parse_args()
    load_env_file()
    claude = claude_from_env()
    if claude is None:
        print("No ANTHROPIC_API_KEY: rules questions say how to set it, and reports have a plain summary.")
    assistant, missing = make_assistant(claude)
    if assistant is None:
        print(missing)
    server, port = serve(RulesService(assistant, claude, missing), f"[::]:{args.port}")
    print(f"Rules service: gRPC on port {port}")
    signal.signal(signal.SIGTERM, lambda signum, frame: server.stop(1))
    server.wait_for_termination()


if __name__ == "__main__":
    main()
