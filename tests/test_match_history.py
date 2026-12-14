"""The match history: the Python game service saves a match over gRPC to
the Go match history service, which keeps it in DynamoDB.

These tests run the real Go service against DynamoDB Local in Docker, never
a real AWS account:

    docker run -d -p 8000:8000 amazon/dynamodb-local

They are skipped if Go isn't installed or DynamoDB Local isn't running.
"""

import os
import shutil
import socket
import subprocess
import time
import uuid
from pathlib import Path
from urllib.parse import urlparse

import grpc
import pytest

from badminton_tracker.history.client import MatchHistoryClient, MatchNotFound
from test_match_stats import GAME

SERVICE_DIR = Path(__file__).resolve().parent.parent / "match_history"
DYNAMODB_LOCAL = os.environ.get("DYNAMODB_ENDPOINT", "http://localhost:8000")


def reachable(url):
    parsed = urlparse(url)
    try:
        with socket.create_connection((parsed.hostname, parsed.port), timeout=1):
            return True
    except OSError:
        return False


def free_port():
    with socket.socket() as sock:
        sock.bind(("localhost", 0))
        return sock.getsockname()[1]


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    if shutil.which("go") is None:
        pytest.skip("Go isn't installed")
    if not reachable(DYNAMODB_LOCAL):
        pytest.skip("DynamoDB Local isn't running. Start it with: docker run -d -p 8000:8000 amazon/dynamodb-local")
    binary = tmp_path_factory.mktemp("bin") / "match_history"
    subprocess.run(["go", "build", "-o", str(binary), "."], cwd=SERVICE_DIR, check=True)
    port = free_port()
    environment = dict(
        os.environ,
        PORT=str(port),
        TABLE_NAME=f"test-matches-{uuid.uuid4().hex[:8]}",
        DYNAMODB_ENDPOINT=DYNAMODB_LOCAL,  # never the real AWS account
        AWS_REGION="us-east-2",
        AWS_ACCESS_KEY_ID="local",
        AWS_SECRET_ACCESS_KEY="local",
    )
    service = subprocess.Popen([str(binary)], env=environment)
    history = MatchHistoryClient(f"localhost:{port}")
    try:
        deadline = time.monotonic() + 15
        while True:
            try:
                history.list_matches()
                break
            except grpc.RpcError:
                assert service.poll() is None, "the match history service stopped"
                assert time.monotonic() < deadline, "the match history service never started"
                time.sleep(0.2)
        yield history
    finally:
        history.close()
        service.terminate()
        service.wait()


def match_on(date, **changes):
    match = dict(GAME, match_id="", date=date)
    match.update(changes)
    return match


def test_a_saved_match_comes_back_the_same(client):
    match_id = client.save_match(match_on("2026-12-12T21:53:57"))

    saved = client.get_match(match_id)

    assert match_id
    assert saved == dict(match_on("2026-12-12T21:53:57"), match_id=match_id)


def test_every_call_is_saved(client):
    saved = client.get_match(client.save_match(match_on("2026-12-12T20:00:00")))

    assert len(saved["rallies"]) == 8
    out = saved["rallies"][2]
    assert (out["winner"], out["call"], out["side"], out["line"]) == ("A", "OUT", "A", "back line")
    assert out["x_m"] == pytest.approx(-0.3)


def test_matches_are_listed_newest_first(client):
    older = client.save_match(match_on("2026-11-01T10:00:00"))
    newer = client.save_match(match_on("2026-12-13T10:00:00"))

    ids = [match["match_id"] for match in client.list_matches()]

    assert ids.index(newer) < ids.index(older)


def test_the_list_has_no_calls_to_keep_it_small(client):
    client.save_match(match_on("2026-12-01T10:00:00"))

    for match in client.list_matches():
        assert "rallies" not in match
        assert match["rally_count"] > 0
        assert set(match) >= {"match_id", "date", "score_a", "score_b", "winner", "replay", "recording"}


def test_the_recording_s3_path_is_added_after_the_upload(client):
    match_id = client.save_match(match_on("2026-12-12T21:00:00"))

    client.attach_recording(match_id, "s3://bucket/recordings/2026-12-12_21-53-57/2026-12-12_21-53-57.mp4")

    assert client.get_match(match_id)["recording"].endswith("2026-12-12_21-53-57.mp4")


def test_a_replay_is_saved_as_a_replay(client):
    match_id = client.save_match(match_on("2026-12-12T22:00:00", replay=True))

    assert client.get_match(match_id)["replay"] is True


def test_an_unknown_match_is_not_found(client):
    with pytest.raises(MatchNotFound):
        client.get_match("no-such-match")
