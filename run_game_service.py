"""The game service. python run_game.py starts it:

    python run_game_service.py [--replay]

Scores the detector's landing events, keeps the live game in Redis and
publishes a score event after every point. Shows the scoreboard and
says the score. Run it again after it stops and it picks up the same score.
With --replay (run_game.py --video) it starts with no coin toss and
Player A serving.
"""

import argparse
import signal
import sys
import tkinter as tk

import redis

from badminton_tracker.monitoring.metrics import GAME_METRICS_PORT, GameMetrics, serve_metrics
from badminton_tracker.services.bus import NO_REDIS_MESSAGE, RedisBus
from badminton_tracker.services.events import KEYS
from badminton_tracker.services.game_window import GameWindow
from badminton_tracker.services.output import print_line_by_line

print_line_by_line()


def main():
    parser = argparse.ArgumentParser(description="Score the detector's landings")
    parser.add_argument("--replay", action="store_true",
                        help="a replayed video: no coin toss, Player A serves first")
    args = parser.parse_args()
    try:
        bus = RedisBus([KEYS])
    except redis.ConnectionError:
        sys.exit(NO_REDIS_MESSAGE)
    metrics = GameMetrics()
    serve_metrics(metrics.registry, GAME_METRICS_PORT)  # for the dashboard
    window = GameWindow(tk.Tk(), bus, replay=args.replay, metrics=metrics)

    def stop(signum, frame):
        window.stop_requested = True  # Ctrl+C: quit at the next poll

    # A plain kill (SIGTERM) just stops it, like a crash: run_game.py starts
    # it again and it picks up the score. The score is saved after every change.
    signal.signal(signal.SIGINT, stop)
    window.run()


if __name__ == "__main__":
    main()
