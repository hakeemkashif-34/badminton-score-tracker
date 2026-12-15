"""The rules service: rules questions and match reports over gRPC (proto/rules.proto).

The Go scoreboard server sends it what the phone asks for:

    Ask          "Ask the rules" box -> the rulebook assistant (rulebook/assistant.py)
    MatchReport  the match record    -> stats (report/stats.py) and a short summary
"""

from concurrent import futures

import grpc

from badminton_tracker.history.messages import match_from_proto
from badminton_tracker.protos import rules_pb2, rules_pb2_grpc
from badminton_tracker.report.stats import match_stats
from badminton_tracker.report.summary import summarize

DEFAULT_PORT = 50052


def player_stats(stats):
    return rules_pb2.PlayerStats(**stats)


def report_message(stats, summary, from_ai):
    players = stats["players"]
    return rules_pb2.MatchReport(
        date=stats["date"], replay=stats["replay"],
        score_a=stats["score"]["A"], score_b=stats["score"]["B"], winner=stats["winner"],
        rallies=stats["rallies"],
        player_a=player_stats(players["A"]), player_b=player_stats(players["B"]),
        longest_run=rules_pb2.Run(**stats["longest_run"]),
        landings=[rules_pb2.Landing(**landing) for landing in stats["landings"]],
        summary=summary, summary_from_ai=from_ai,
    )


class RulesService(rules_pb2_grpc.RulesServicer):
    def __init__(self, assistant, claude, missing_reason=""):
        """assistant is a RulesAssistant, or None if there is no rulebook yet
        (missing_reason says why). claude writes the report summary, or None."""
        self.assistant = assistant
        self.claude = claude
        self.missing_reason = missing_reason or "The rulebook isn't loaded."

    def Ask(self, request, context):
        if self.assistant is None:
            return rules_pb2.AskReply(found=False, answer=self.missing_reason)
        answer = self.assistant.ask(request.question)
        print(f"Rules question: {request.question!r} -> {'found' if answer.found else 'not found'}")
        return rules_pb2.AskReply(found=answer.found, answer=answer.answer, why=answer.why, laws=answer.laws)

    def MatchReport(self, request, context):
        stats = match_stats(match_from_proto(request.match))
        summary, from_ai = summarize(stats, self.claude)
        return rules_pb2.MatchReportReply(report=report_message(stats, summary, from_ai))


def serve(service, address=f"[::]:{DEFAULT_PORT}"):
    """Starts the gRPC server. Returns (server, port): port is the real one
    if address ends in :0."""
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=4))
    rules_pb2_grpc.add_RulesServicer_to_server(service, server)
    port = server.add_insecure_port(address)
    server.start()
    return server, port
