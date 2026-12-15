"""The rules service over gRPC: the Go scoreboard server sends it rules
questions and match report requests. Here a Python gRPC client stands in
for the Go server, and fakes stand in for Claude and the embedding model."""

import grpc
import pytest

from badminton_tracker.history.messages import match_from_proto, match_to_proto
from badminton_tracker.protos import rules_pb2, rules_pb2_grpc
from badminton_tracker.rulebook.assistant import RulesAssistant
from badminton_tracker.rulebook.chunks import chunk_pages
from badminton_tracker.rulebook.index import RulebookIndex
from badminton_tracker.services.rules_service import RulesService, serve
from rulebook_helpers import PAGES, FakeEmbedder
from test_match_stats import GAME
from test_match_summary import FakeClaude as FakeSummaryClaude
from test_rules_assistant import FakeClaude, NET_QUESTION


class BothClaude:
    """Answers rules questions and writes summaries, like the real one."""

    def __init__(self):
        self.rules = FakeClaude({"found": True, "laws": ["13.4.1"], "answer": "Fault. The other player wins the rally.",
                                "why": "Your racket touched the net (Law 13.4.1)."})
        self.summary = FakeSummaryClaude("Player B came back with 4 points in a row, and it was level when it stopped.")

    def ask_json(self, system, prompt, schema):
        claude = self.summary if "summary" in schema["properties"] else self.rules
        return claude.ask_json(system, prompt, schema)


@pytest.fixture
def stub():
    claude = BothClaude()
    embedder = FakeEmbedder()
    assistant = RulesAssistant(RulebookIndex.build(chunk_pages(PAGES), embedder), embedder, claude)
    server, port = serve(RulesService(assistant, claude), "localhost:0")
    channel = grpc.insecure_channel(f"localhost:{port}")
    yield rules_pb2_grpc.RulesStub(channel)
    channel.close()
    server.stop(0)


def test_ask_over_grpc(stub):
    reply = stub.Ask(rules_pb2.AskRequest(question=NET_QUESTION), timeout=5)

    assert reply.found is True
    assert list(reply.laws) == ["13.4.1"]
    assert reply.answer == "Fault. The other player wins the rally."
    assert reply.why == "Your racket touched the net."


def test_match_report_over_grpc(stub):
    reply = stub.MatchReport(rules_pb2.MatchReportRequest(match=match_to_proto(GAME)), timeout=5)

    report = reply.report
    assert (report.score_a, report.score_b) == (4, 4)
    assert report.player_a.won_by_landing_in == 2
    assert report.player_b.lost_by_hitting_out == 2
    assert dict(report.player_b.out_lines) == {"back line": 1, "far sideline": 1}
    assert (report.longest_run.player, report.longest_run.points) == ("B", 4)
    assert len(report.landings) == 7
    assert report.landings[0].call == "IN"
    assert (report.player_a.longest_run, report.player_b.longest_run) == (3, 4)
    assert report.summary == "Player B came back with 4 points in a row, and it was level when it stopped."
    assert report.summary_from_ai is True


def test_without_a_rulebook_ask_says_where_to_put_it():
    server, port = serve(RulesService(None, None, missing_reason="Put the PDF in rules/"), "localhost:0")
    try:
        with grpc.insecure_channel(f"localhost:{port}") as channel:
            reply = rules_pb2_grpc.RulesStub(channel).Ask(rules_pb2.AskRequest(question="Is it in?"), timeout=5)
    finally:
        server.stop(0)

    assert reply.found is False
    assert "rules/" in reply.answer


def test_report_works_without_claude():
    server, port = serve(RulesService(None, None), "localhost:0")
    try:
        with grpc.insecure_channel(f"localhost:{port}") as channel:
            reply = rules_pb2_grpc.RulesStub(channel).MatchReport(
                rules_pb2.MatchReportRequest(match=match_to_proto(GAME)), timeout=5)
    finally:
        server.stop(0)

    assert reply.report.summary_from_ai is False
    assert reply.report.summary  # the plain summary


def test_a_match_goes_to_protobuf_and_back_unchanged():
    assert match_from_proto(match_to_proto(GAME)) == GAME
