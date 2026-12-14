"""The game service's rules: landing events and keys in, score events out.

It runs the rules engine, keeps the live game in Redis so a restart
picks up the same score, and publishes a score event after every change.
The bus is Redis (see bus.py) and the view is the Tkinter scoreboard and
the voice (see game_window.py), so tests can use fakes for both.

A live game starts with a coin toss (F). A replay starts straight away
with Player A serving, so every replay of a video gives the same score.

It also keeps the match record (every call, see history/match_record.py)
for the match report, and saves it to the match history when the game
ends with Esc. The record only writes down what the rules engine decided.
"""

import random
from datetime import datetime

from badminton_tracker.referee.coin_toss import TOSS_PROMPT, describe_toss
from badminton_tracker.referee.coin_toss import flip_coin as toss_coin
from badminton_tracker.rules.singles_game import GameOverError, NothingToUndoError, Player, SinglesGame
from badminton_tracker.history.match_record import new_match, rally_from, with_score
from badminton_tracker.scoreboard.announcer import build_rally_call, build_score_call
from badminton_tracker.services.events import (
    GAME_KEY,
    LAST_MATCH_KEY,
    MATCH_KEY,
    SCORE_KEY,
    SCORES,
    game_state,
    landing_winner,
    restore_game,
    score_event,
)

GAME_OVER_MESSAGE = "  Not counted: the game is over. Press N for a new game."
REPLAY_MESSAGE = "Player A serves first."  # the scoreboards show REPLAY above the scores


class GameService:
    def __init__(self, bus, view, rng=None, replay=False, metrics=None, saver=None, clock=None):
        """metrics is a GameMetrics for the dashboard, or None. saver saves the
        match when the game ends (a MatchHistoryClient), or None. clock gives
        the date and time a game starts (datetime.now)."""
        self.bus = bus
        self.metrics = metrics
        self.view = view
        self.rng = rng or random.Random()
        self.replay = replay
        state = bus.load(GAME_KEY)
        self.game, self.toss_message = restore_game(state)
        # Carry on after the last landing read, or after the newest one on a first start.
        self.last_landing_id = (state or {}).get("last_landing") or bus.last_landing_id()
        self.out_of_bounds = False
        self.saver = saver
        self.clock = clock or datetime.now
        # The match record carries on after a restart, if it is for this game.
        saved_match = bus.load(MATCH_KEY)
        self.match = saved_match if self.game is not None and saved_match else None

    @property
    def waiting_for_toss(self):
        return self.game is None

    def start(self):
        """Show and publish the game picked up from Redis, or the coin toss.
        A replay with no game to pick up starts playing straight away."""
        if self.waiting_for_toss and self.replay:
            self.start_replay()
            return
        if self.waiting_for_toss:
            print(TOSS_PROMPT)
        else:
            print(f"Picked up the game from Redis: {self.game.score_for(Player.A)} to "
                  f"{self.game.score_for(Player.B)}.")
        self.changed("restore")

    def read_landings(self):
        """Score every new landing in the stream. Returns how many there were."""
        landings = self.bus.landings_after(self.last_landing_id)
        for entry_id, event in landings:
            self.on_landing(event, entry_id)
        return len(landings)

    def on_landing(self, event, entry_id=None):
        if entry_id is not None:
            self.last_landing_id = entry_id  # saved with the next change
        if self.metrics is not None:
            self.metrics.call(event["call"], event.get("stop_to_call_s"))
        if self.waiting_for_toss:
            return
        if self.game.is_game_over:
            print(GAME_OVER_MESSAGE)
            return
        self.point(landing_winner(event), out_of_bounds=event["call"] == "OUT", cause="landing", landing=event)

    def handle_key(self, key):
        """F, N, A, B and U. The window handles the rest."""
        if key == "f" and self.waiting_for_toss and not self.replay:
            self.flip_coin()
        elif key == "n":
            self.new_game()
        elif key in ("a", "b") and not self.waiting_for_toss:
            self.point(Player[key.upper()], cause="key")
        elif key == "u" and not self.waiting_for_toss:
            self.undo()

    def flip_coin(self):
        toss = toss_coin(self.rng)
        text = describe_toss(toss)
        print(text)
        self.game = SinglesGame(first_server=toss.server)
        self.match = new_match(toss.server, self.replay, self.clock())
        self.toss_message = text
        self.out_of_bounds = False
        self.changed("toss", text)

    def start_replay(self):
        """No coin toss: Player A serves first."""
        print(REPLAY_MESSAGE)
        self.game = SinglesGame(first_server=Player.A)
        self.match = new_match(Player.A, self.replay, self.clock())
        self.toss_message = REPLAY_MESSAGE
        self.out_of_bounds = False
        self.changed("replay", REPLAY_MESSAGE)

    def new_game(self):
        """Back to the coin toss, or a fresh start in a replay."""
        if self.replay:
            self.start_replay()
            return
        self.game = None
        self.match = None
        self.toss_message = None
        self.out_of_bounds = False
        print(TOSS_PROMPT)
        self.changed("new_game")

    def point(self, winner, out_of_bounds=False, cause="key", landing=None):
        try:
            self.game.record_rally_won_by(winner)
        except GameOverError:
            return  # ignore extra points after the game ends
        if self.match is not None:
            self.match["rallies"].append(rally_from(len(self.match["rallies"]) + 1, winner, landing))
        self.out_of_bounds = out_of_bounds
        self.changed(cause, build_rally_call(self.game, out_of_bounds))

    def undo(self):
        try:
            self.game.undo_last_point()
        except NothingToUndoError:
            return
        if self.match is not None and self.match["rallies"]:
            self.match["rallies"].pop()
        self.out_of_bounds = False
        self.changed("undo", build_score_call(self.game))

    def changed(self, cause, speech=None):
        """Save the game, publish the score, update the scoreboard and say it."""
        event = score_event(self.game, cause, self.toss_message, self.replay)
        self.bus.save(GAME_KEY, game_state(self.game, self.toss_message, self.last_landing_id))
        self.bus.save(MATCH_KEY, self.current_match())
        self.bus.save(SCORE_KEY, event)
        self.bus.publish(SCORES, event)
        self.view.show(self.game, self.out_of_bounds, self.toss_message)
        if speech is not None:
            self.view.speak(speech)

    def current_match(self):
        """The match record with the current score, or None before the coin toss."""
        if self.game is None or self.match is None:
            return None
        return with_score(self.match, self.game)

    def end_match(self):
        """Esc: save the match to the match history and tell the phones the
        game has ended, so they show the report. Returns the match ID, or
        None if nothing was saved. Never changes the score."""
        match = self.current_match()
        match_id = ""
        if match is not None and match["rallies"] and self.saver is not None:
            try:
                match_id = self.saver.save_match(match)
                print(f"Saved the match to the match history: {match_id}")
            except Exception as error:  # the service or DynamoDB isn't reachable
                print(f"Couldn't save the match to the match history: {error}")
        elif match is not None and match["rallies"]:
            print("The match history isn't connected, so the match wasn't saved.")
        if match_id:
            self.bus.save(LAST_MATCH_KEY, match_id)
        if self.game is not None:
            event = score_event(self.game, "end", self.toss_message, self.replay)
            event["match_id"] = match_id
            self.bus.save(SCORE_KEY, event)
            self.bus.publish(SCORES, event)
        return match_id or None
