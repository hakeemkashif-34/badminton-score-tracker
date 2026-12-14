"""Talks to the Go match history service over gRPC (see proto/match_history.proto).

It listens on localhost:50051 while python run_game.py runs, in Docker
Compose or, with --k8s, in the kind cluster. MATCH_HISTORY_ADDR changes it.
"""

import os

import grpc

from badminton_tracker.history.messages import match_from_proto, match_to_proto, summary_from_proto
from badminton_tracker.protos import match_history_pb2 as messages
from badminton_tracker.protos import match_history_pb2_grpc

DEFAULT_ADDRESS = "localhost:50051"
TIMEOUT_S = 5


class MatchNotFound(Exception):
    pass


def default_address(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get("MATCH_HISTORY_ADDR", DEFAULT_ADDRESS)


class MatchHistoryClient:
    def __init__(self, address=None):
        self.channel = grpc.insecure_channel(address or default_address())
        self.stub = match_history_pb2_grpc.MatchHistoryStub(self.channel)

    def save_match(self, match):
        """Saves the match record. Returns its new match ID."""
        reply = self.stub.SaveMatch(messages.SaveMatchRequest(match=match_to_proto(match)), timeout=TIMEOUT_S)
        return reply.match_id

    def get_match(self, match_id):
        try:
            return match_from_proto(self.stub.GetMatch(messages.GetMatchRequest(match_id=match_id),
                                                       timeout=TIMEOUT_S))
        except grpc.RpcError as error:
            if error.code() == grpc.StatusCode.NOT_FOUND:
                raise MatchNotFound(match_id) from None
            raise

    def list_matches(self, limit=0):
        """Every match, newest first, without its calls."""
        reply = self.stub.ListMatches(messages.ListMatchesRequest(limit=limit), timeout=TIMEOUT_S)
        return [summary_from_proto(summary) for summary in reply.matches]

    def attach_recording(self, match_id, recording):
        self.stub.AttachRecording(messages.AttachRecordingRequest(match_id=match_id, recording=recording),
                                  timeout=TIMEOUT_S)

    def close(self):
        self.channel.close()
