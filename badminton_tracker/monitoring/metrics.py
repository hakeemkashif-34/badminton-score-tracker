"""Numbers for the dashboard, served for Prometheus to read every few seconds.

    detector       frames per second, shuttles found, shuttles ignored
                   (too far outside the court, in a person's hands)
    game service   calls made (IN or OUT), time from stop to call

Each service serves its own numbers on its own port. Prometheus, in
Docker, reads them at host.docker.internal. Counting only: nothing here
changes a call or the score, and a busy port doesn't stop the game.
"""

from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram, start_http_server

DETECTOR_METRICS_PORT = 9101
GAME_METRICS_PORT = 9102
# Prometheus runs in Docker, so it can't reach a port open on 127.0.0.1 only.
LISTEN_ADDRESS = "0.0.0.0"
IGNORED_REASONS = ("too_far_outside", "in_hands")
# Seconds from the shuttle stopping to the call. A call takes about 1 to 2 seconds.
STOP_TO_CALL_BUCKETS = (0.5, 1.0, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0, 5.0, 10.0)


class DetectorMetrics:
    def __init__(self):
        self.registry = CollectorRegistry()
        self._frames_per_second = Gauge(
            "detector_frames_per_second", "Frames the detector checks each second", registry=self.registry)
        self.frames = Counter("detector_frames", "Frames checked", registry=self.registry)
        self.shuttles_found = Counter(
            "detector_shuttles_found", "Shuttles found and kept", registry=self.registry)
        self.shuttles_ignored = Counter(
            "detector_shuttles_ignored", "Shuttles found but ignored", ["reason"], registry=self.registry)
        for reason in IGNORED_REASONS:
            self.shuttles_ignored.labels(reason=reason)

    def frame(self, found, too_far_outside, in_hands):
        self.frames.inc()
        self.shuttles_found.inc(found)
        self.shuttles_ignored.labels(reason="too_far_outside").inc(too_far_outside)
        self.shuttles_ignored.labels(reason="in_hands").inc(in_hands)

    def frames_per_second(self, rate):
        self._frames_per_second.set(rate)


class GameMetrics:
    def __init__(self):
        self.registry = CollectorRegistry()
        self.calls = Counter("game_calls", "Landing calls the game service got", ["call"],
                             registry=self.registry)
        for call in ("IN", "OUT"):
            self.calls.labels(call=call)
        self.stop_to_call = Histogram(
            "game_stop_to_call_seconds", "Seconds from the shuttle stopping to the call",
            buckets=STOP_TO_CALL_BUCKETS, registry=self.registry)

    def call(self, call, stop_to_call_s):
        """call is "IN" or "OUT". stop_to_call_s is None for older landing events."""
        self.calls.labels(call=call).inc()
        if stop_to_call_s is not None:
            self.stop_to_call.observe(stop_to_call_s)


def serve_metrics(registry, port, address=LISTEN_ADDRESS):
    """Serve /metrics in the background. The server, or None if the port is busy."""
    try:
        server, _thread = start_http_server(port, addr=address, registry=registry)
    except OSError as error:
        print(f"Port {port} is busy ({error}), so the dashboard won't show these numbers.")
        return None
    return server
