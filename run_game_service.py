"""The game service. python run_game.py starts it:

    python run_game_service.py

Scores the detector's landing events, keeps the live game in Redis and
publishes a score event after every point. Shows the scoreboard and
says the score. Run it again after it stops and it picks up the same score.
"""

import signal
import sys
import tkinter as tk

import redis

from badminton_tracker.services.bus import NO_REDIS_MESSAGE, RedisBus
from badminton_tracker.services.events import KEYS
from badminton_tracker.services.game_window import GameWindow


def main():
    try:
        bus = RedisBus([KEYS])
    except redis.ConnectionError:
        sys.exit(NO_REDIS_MESSAGE)
    window = GameWindow(tk.Tk(), bus)

    def stop(signum, frame):
        window.stop_requested = True  # Ctrl+C: quit at the next poll

    # A plain kill (SIGTERM) just stops it, like a crash: run_game.py starts
    # it again and it picks up the score. The score is saved after every change.
    signal.signal(signal.SIGINT, stop)
    window.run()


if __name__ == "__main__":
    main()
