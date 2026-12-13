"""End to end through Redis with fake landing events.

A fake detector runs the real landing rules on fake detections and
publishes a landing event for each call. The game service picks them up
from Redis, scores them and publishes score events. The Go scoreboard
server, if Go is installed, pushes those to a WebSocket client like a
phone.

Needs Redis on localhost:6379 (docker compose up -d redis), otherwise
these tests are skipped. Don't run them during a game: they clear the
live game state in Redis.
"""

import os
import random
import shutil
import socket
import subprocess
import time
from pathlib import Path

import pytest

from badminton_tracker.referee.rally import describe_call
from badminton_tracker.rules.singles_game import Player
from badminton_tracker.services.bus import RedisBus
from badminton_tracker.services.events import (
    GAME_KEY,
    KEYS,
    LANDINGS,
    SCORE_KEY,
    SCORES,
    decode,
    landing_event,
)
from badminton_tracker.scoreboard.announcer import build_rally_call
from badminton_tracker.services.game_service import GameService
from test_fake_game import IN_ON_A, IN_ON_B, OUT_PAST_A, OUT_PAST_B, FakeMatch
from test_game_service import FakeView
from websocket_client import WebSocketClient

REDIS_URL = "redis://localhost:6379/0"
SERVER_DIR = Path(__file__).resolve().parent.parent / "scoreboard_server"
TAILS_SEED = 0  # random.Random(0) flips Tails: Player B serves first

# 19 all, then Player B takes the last 2 rallies: every kind of call.
RALLIES = [IN_ON_B, IN_ON_A, OUT_PAST_A, OUT_PAST_B] * 9 + [IN_ON_B, IN_ON_A, IN_ON_A, OUT_PAST_B]


@pytest.fixture
def redis_client():
    redis = pytest.importorskip("redis")
    client = redis.Redis.from_url(REDIS_URL, decode_responses=True)
    try:
        client.ping()
    except redis.ConnectionError:
        pytest.skip("Redis isn't running on localhost:6379. Start it with: docker compose up -d redis")
    client.delete(GAME_KEY, SCORE_KEY, LANDINGS)
    yield client
    client.delete(GAME_KEY, SCORE_KEY, LANDINGS)


class OneProcessMatch(FakeMatch):
    """How run_game scored before the split: the call straight into the game,
    said with "Out of bounds" first when it was OUT."""

    def frame(self, detections):
        call = self.referee.update(detections, self.time)
        self.time += 1 / 30
        if call is not None:
            self.calls.append(describe_call(call))
            self.game.record_rally_won_by(call.winner)
            self.spoken.append(build_rally_call(self.game, not call.is_in))


class FakeDetector(FakeMatch):
    """The detector service's landing rules, publishing a landing event per call."""

    def __init__(self, bus):
        super().__init__()
        self.bus = bus

    def frame(self, detections):
        call = self.referee.update(detections, self.time)
        if call is not None:
            self.calls.append(describe_call(call))
            self.bus.add_landing(landing_event(call, self.time))
        self.time += 1 / 30


class Pump:
    """Has the game service read the landing stream, like its window does."""

    def __init__(self, service):
        self.service = service
        self.landings = 0

    def until(self, landings, timeout=5.0):
        deadline = time.monotonic() + timeout
        while self.landings < landings:
            assert time.monotonic() < deadline, "the game service never got the landing"
            self.landings += self.service.read_landings()
            time.sleep(0.002)


def received(bus, count, timeout=5.0):
    events = []
    deadline = time.monotonic() + timeout
    while len(events) < count and time.monotonic() < deadline:
        events += [event for _channel, event in bus.messages()]
        time.sleep(0.002)
    return events


def play_whole_game(detector, pump):
    for spot in RALLIES:
        detector.rally(spot)
        pump.until(len(detector.calls))


def test_whole_game_through_redis_gives_the_same_calls_and_score(redis_client):
    # Before the split: one process, the referee scoring the game directly.
    direct = OneProcessMatch(first_server=Player.B)
    for spot in RALLIES:
        direct.rally(spot)

    listener = RedisBus([SCORES], REDIS_URL)
    game_bus = RedisBus([KEYS], REDIS_URL)
    view = FakeView()
    service = GameService(game_bus, view, random.Random(TAILS_SEED))
    service.start()
    service.handle_key("f")
    detector = FakeDetector(RedisBus([], REDIS_URL))

    play_whole_game(detector, Pump(service))

    assert detector.calls == direct.calls
    assert view.spoken[1:] == direct.spoken  # after "Tails. Player B serves first."
    assert service.game.scores == direct.game.scores == {Player.A: 19, Player.B: 21}

    scores = received(listener, 2 + len(RALLIES))  # restore, toss, then one per point
    assert [event["cause"] for event in scores[:2]] == ["restore", "toss"]
    assert len(scores) == 2 + len(RALLIES)
    assert scores[-1]["score"] == {"A": 19, "B": 21}
    assert scores[-1]["game_over"] is True
    assert scores[-1]["winner"] == "B"
    assert decode(redis_client.get(SCORE_KEY)) == scores[-1]


def test_restarted_game_service_picks_up_the_score_from_redis(redis_client):
    game_bus = RedisBus([KEYS], REDIS_URL)
    service = GameService(game_bus, FakeView(), random.Random(TAILS_SEED))
    service.start()
    service.handle_key("f")
    detector = FakeDetector(RedisBus([], REDIS_URL))
    pump = Pump(service)
    for spot in (IN_ON_B, IN_ON_B, IN_ON_A):
        detector.rally(spot)
        pump.until(len(detector.calls))
    game_bus.close()

    restarted_bus = RedisBus([KEYS], REDIS_URL)
    restarted = GameService(restarted_bus, FakeView(), random.Random(7))
    restarted.start()
    assert restarted.game.scores == {Player.A: 2, Player.B: 1}
    assert restarted.game.server == Player.B

    # And it keeps scoring new landings.
    detector.rally(IN_ON_B)
    Pump(restarted).until(1)
    assert restarted.game.scores == {Player.A: 3, Player.B: 1}


def test_landing_while_the_game_service_is_stopped_is_scored_after_the_restart(redis_client):
    game_bus = RedisBus([KEYS], REDIS_URL)
    service = GameService(game_bus, FakeView(), random.Random(TAILS_SEED))
    service.start()
    service.handle_key("f")
    detector = FakeDetector(RedisBus([], REDIS_URL))
    detector.rally(IN_ON_B)
    Pump(service).until(1)
    game_bus.close()

    detector.rally(IN_ON_A)  # nobody is reading the landings now

    restarted = GameService(RedisBus([KEYS], REDIS_URL), FakeView(), random.Random(7))
    restarted.start()
    Pump(restarted).until(1)
    assert restarted.game.scores == {Player.A: 1, Player.B: 1}



def test_replay_scores_landings_without_a_coin_toss(redis_client):
    listener = RedisBus([SCORES], REDIS_URL)
    service = GameService(RedisBus([KEYS], REDIS_URL), FakeView(), random.Random(TAILS_SEED), replay=True)
    service.start()  # no F
    detector = FakeDetector(RedisBus([], REDIS_URL))

    detector.rally(IN_ON_B)
    Pump(service).until(1)

    first = received(listener, 1)[0]
    assert first["cause"] == "replay"
    assert first["server"] == "A"
    assert first["replay"] is True
    assert first["toss"] == "Player A serves first."
    assert service.game.scores == {Player.A: 1, Player.B: 0}

def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture
def scoreboard_server(redis_client, tmp_path):
    if shutil.which("go") is None:
        pytest.skip("Go isn't installed here. The Go tests run in Docker instead.")
    binary = tmp_path / "scoreboard"
    subprocess.run(["go", "build", "-o", str(binary), "."], cwd=SERVER_DIR, check=True)
    port = free_port()
    env = dict(os.environ, PORT=str(port), REDIS_ADDR="localhost:6379", HOST_IP="192.0.2.10")
    process = subprocess.Popen([str(binary)], env=env, stdout=subprocess.PIPE, text=True)
    first_line = process.stdout.readline()
    deadline = time.monotonic() + 10
    while True:
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
            break
        except OSError:
            assert time.monotonic() < deadline, "the scoreboard server didn't start"
            time.sleep(0.05)
    yield port, first_line
    process.terminate()
    process.wait(timeout=5)


def test_phone_gets_the_score_over_a_websocket(scoreboard_server):
    port, first_line = scoreboard_server
    assert f"http://192.0.2.10:{port}" in first_line

    game_bus = RedisBus([KEYS], REDIS_URL)
    service = GameService(game_bus, FakeView(), random.Random(TAILS_SEED))
    service.start()
    service.handle_key("f")

    phone = WebSocketClient("127.0.0.1", port)
    try:
        latest = decode(phone.receive())  # sent as soon as the phone connects
        assert latest["cause"] == "toss"
        assert latest["server"] == "B"
        assert latest["serving_side"] == "right"
        assert latest["replay"] is False  # a live game: no REPLAY label

        detector = FakeDetector(RedisBus([], REDIS_URL))
        pump = Pump(service)
        detector.rally(IN_ON_B)
        pump.until(1)
        event = decode(phone.receive())
        assert event["score"] == {"A": 1, "B": 0}
        assert event["server"] == "A"
        assert event["serving_side"] == "left"

        detector.rally(OUT_PAST_A)
        pump.until(2)
        assert decode(phone.receive())["score"] == {"A": 2, "B": 0}
    finally:
        phone.close()


def test_phone_page_uses_the_player_colours(scoreboard_server):
    port, _ = scoreboard_server
    with socket.create_connection(("127.0.0.1", port), timeout=5) as sock:
        sock.sendall(b"GET / HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n")
        page = b""
        while chunk := sock.recv(65536):
            page += chunk
    page = page.decode().lower()
    assert " 200 " in page.split("\r\n")[0]
    assert "#2f8cff" in page
    assert "#ff8a1f" in page
