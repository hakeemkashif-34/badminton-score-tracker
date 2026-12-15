"""The game service. python run_game.py starts it:

    python run_game_service.py [--replay] [--qr-link URL]

Scores the detector's landing events, keeps the live game in Redis and
publishes a score event after every point. Shows the scoreboard and
says the score. Run it again after it stops and it picks up the same score.
With --replay (run_game.py --video) it starts with no coin toss and
Player A serving. With --qr-link, the scoreboard window opens on a QR
code of that link, so a phone can open the phone scoreboard before play.

When the game ends with Esc, the match is saved to the match history
service over gRPC (localhost:50051, see run_history.py).
"""

import argparse
import signal
import sys

from badminton_tracker.services.output import print_line_by_line

print_line_by_line()


def options(argv):
    parser = argparse.ArgumentParser(description="Score the detector's landings")
    parser.add_argument("--replay", action="store_true",
                        help="a replayed video: no coin toss, Player A serves first")
    parser.add_argument("--qr-link", default="",
                        help="the link the scoreboard window's QR view opens")
    return parser.parse_args(argv)


def main():
    # Imported here, so options() can be tested without Tkinter.
    import tkinter as tk

    import redis

    from badminton_tracker.history.client import MatchHistoryClient
    from badminton_tracker.monitoring.metrics import GAME_METRICS_PORT, GameMetrics, serve_metrics
    from badminton_tracker.services.bus import NO_REDIS_MESSAGE, RedisBus
    from badminton_tracker.services.events import KEYS
    from badminton_tracker.services.game_window import GameWindow

    args = options(sys.argv[1:])
    try:
        bus = RedisBus([KEYS])
    except redis.ConnectionError:
        sys.exit(NO_REDIS_MESSAGE)
    metrics = GameMetrics()
    serve_metrics(metrics.registry, GAME_METRICS_PORT)  # for the dashboard
    # The connection is only made when the match is saved, at the end.
    window = GameWindow(tk.Tk(), bus, replay=args.replay, metrics=metrics, saver=MatchHistoryClient(),
                        qr_link=args.qr_link)

    def stop(signum, frame):
        window.stop_requested = True  # Ctrl+C: quit at the next poll

    # A plain kill (SIGTERM) just stops it, like a crash: run_game.py starts
    # it again and it picks up the score. The score is saved after every change.
    signal.signal(signal.SIGINT, stop)
    window.run()


if __name__ == "__main__":
    main()
