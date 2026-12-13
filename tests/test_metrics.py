"""Numbers for the dashboard: the detector's speed and shuttles, and the
game service's calls. Counting must never change a call or the score."""

import urllib.request

from prometheus_client import generate_latest

from badminton_tracker.court.geometry import compute_homography
from badminton_tracker.detector.detector import Detection
from badminton_tracker.monitoring.metrics import (
    DETECTOR_METRICS_PORT,
    GAME_METRICS_PORT,
    DetectorMetrics,
    GameMetrics,
    serve_metrics,
)
from badminton_tracker.referee.auto_referee import AutoReferee, Throttle
from badminton_tracker.referee.person_filter import PersonSchedule
from badminton_tracker.rules.singles_game import Player
from badminton_tracker.services.detector_app import DetectorApp
from badminton_tracker.services.events import decode, encode, landing_event
from badminton_tracker.services.game_service import GameService
from test_fake_game import FLAT_CORNERS_PX, IN_ON_B, shuttle_at
from test_game_service import FakeBus, FakeView, landing


def value(registry, name, labels=None):
    return registry.get_sample_value(name, labels or {})


# Detector


def test_detector_and_game_service_use_their_own_ports():
    assert DETECTOR_METRICS_PORT != GAME_METRICS_PORT


def test_detector_counts_shuttles_found_and_ignored():
    metrics = DetectorMetrics()

    metrics.frame(found=1, too_far_outside=2, in_hands=0)
    metrics.frame(found=0, too_far_outside=0, in_hands=1)

    assert value(metrics.registry, "detector_frames_total") == 2
    assert value(metrics.registry, "detector_shuttles_found_total") == 1
    assert value(metrics.registry, "detector_shuttles_ignored_total", {"reason": "too_far_outside"}) == 2
    assert value(metrics.registry, "detector_shuttles_ignored_total", {"reason": "in_hands"}) == 1


def test_both_ignored_reasons_show_from_the_start():
    """So the dashboard shows 0 instead of No data before the first one."""
    metrics = DetectorMetrics()

    assert value(metrics.registry, "detector_shuttles_ignored_total", {"reason": "too_far_outside"}) == 0
    assert value(metrics.registry, "detector_shuttles_ignored_total", {"reason": "in_hands"}) == 0


def test_detector_frames_per_second():
    metrics = DetectorMetrics()

    metrics.frames_per_second(12.5)

    assert value(metrics.registry, "detector_frames_per_second") == 12.5


class FakeShuttleDetector:
    def __init__(self, detections):
        self.detections = detections

    def detect(self, frame):
        return list(self.detections)


class FakePersonDetector:
    def __init__(self, people):
        self.people = people

    def detect(self, frame):
        return self.people


def detector_app(detections, people=(), metrics=None):
    """A DetectorApp with only what check_frame needs, no windows."""
    app = DetectorApp.__new__(DetectorApp)
    app.frame = None
    app.detector = FakeShuttleDetector(detections)
    app.person_detector = FakePersonDetector(list(people))
    app.person_schedule = PersonSchedule()
    app.people = []
    app.referee = AutoReferee(compute_homography(FLAT_CORNERS_PX))
    app.ignored_throttle = Throttle()
    app.hands_throttle = Throttle()
    app.never_in_air_throttle = Throttle()
    app.rate_started = None
    app.rate_frames = 0
    app.metrics = metrics
    return app


def test_detector_app_counts_each_frame(capsys):
    metrics = DetectorMetrics()
    on_court = shuttle_at(*IN_ON_B)
    far_away = shuttle_at(5000, 250)
    in_hand = Detection(195, 95, 205, 105, 0.8)  # chest height on the person below
    person = Detection(150, 0, 250, 400, 0.9)
    app = detector_app([on_court, far_away, in_hand], people=[person], metrics=metrics)

    app.check_frame(0.0, lambda t: [])

    assert app.detections == [on_court]
    assert value(metrics.registry, "detector_shuttles_found_total") == 1
    assert value(metrics.registry, "detector_shuttles_ignored_total", {"reason": "too_far_outside"}) == 1
    assert value(metrics.registry, "detector_shuttles_ignored_total", {"reason": "in_hands"}) == 1


def test_detector_app_works_without_metrics(capsys):
    app = detector_app([shuttle_at(*IN_ON_B)])

    app.check_frame(0.0, lambda t: [])

    assert len(app.detections) == 1


def test_the_landing_event_carries_the_time_from_stop_to_call():
    class Call:
        class half:
            name = "B"
        is_in = True
        distance_m = 0.5

    event = decode(encode(landing_event(Call, 12.0, stop_to_call_s=1.25)))

    assert event["stop_to_call_s"] == 1.25
    assert event["time"] == 12.0


def test_a_landing_event_without_the_time_from_stop_to_call_is_still_read():
    event = decode(encode(landing("A")))

    assert "stop_to_call_s" not in event


# Game service


def test_game_metrics_count_in_and_out_calls():
    metrics = GameMetrics()

    metrics.call("IN", 1.5)
    metrics.call("IN", None)
    metrics.call("OUT", 0.5)

    assert value(metrics.registry, "game_calls_total", {"call": "IN"}) == 2
    assert value(metrics.registry, "game_calls_total", {"call": "OUT"}) == 1
    assert value(metrics.registry, "game_stop_to_call_seconds_count") == 2
    assert value(metrics.registry, "game_stop_to_call_seconds_sum") == 2.0


def test_game_service_counts_every_call_it_gets():
    metrics = GameMetrics()
    service = GameService(FakeBus(), FakeView(), replay=True, metrics=metrics)
    service.start()

    service.on_landing(dict(landing("B", "IN"), stop_to_call_s=1.0), "1-0")
    service.on_landing(landing("A", "OUT"), "2-0")

    assert value(metrics.registry, "game_calls_total", {"call": "IN"}) == 1
    assert value(metrics.registry, "game_calls_total", {"call": "OUT"}) == 1
    assert value(metrics.registry, "game_stop_to_call_seconds_sum") == 1.0


def test_counting_calls_does_not_change_the_score():
    with_metrics = GameService(FakeBus(), FakeView(), replay=True, metrics=GameMetrics())
    without = GameService(FakeBus(), FakeView(), replay=True)
    landings = [landing("B", "IN"), landing("A", "OUT"), landing("A", "IN"), landing("B", "OUT")] * 6

    for service in (with_metrics, without):
        service.start()
        for number, event in enumerate(landings, 1):
            service.on_landing(dict(event, stop_to_call_s=1.0), f"{number}-0")

    assert with_metrics.bus.scores() == without.bus.scores()
    assert with_metrics.game.score_for(Player.A) == without.game.score_for(Player.A)


# Serving


def test_metrics_are_served_over_http():
    metrics = GameMetrics()
    metrics.call("OUT", 0.75)
    server = serve_metrics(metrics.registry, 0)
    try:
        port = server.server_port
        text = urllib.request.urlopen(f"http://127.0.0.1:{port}/metrics", timeout=5).read().decode()
    finally:
        server.shutdown()

    assert 'game_calls_total{call="OUT"} 1.0' in text


def test_a_busy_port_does_not_stop_the_game(capsys):
    metrics = DetectorMetrics()
    first = serve_metrics(metrics.registry, 0)
    try:
        second = serve_metrics(metrics.registry, first.server_port)
    finally:
        first.shutdown()

    assert second is None
    assert "dashboard" in capsys.readouterr().out.lower()


def test_metrics_text_names_every_dashboard_number():
    text = (generate_latest(DetectorMetrics().registry) + generate_latest(GameMetrics().registry)).decode()

    for name in ["detector_frames_per_second", "detector_shuttles_found_total",
                 "detector_shuttles_ignored_total", "game_calls_total", "game_stop_to_call_seconds"]:
        assert name in text
