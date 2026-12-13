"""The game service: landing events in, score events out, live state in Redis.

A fake bus stands in for Redis and a fake view for the Tkinter scoreboard
and the voice, so these tests need neither.
"""

import random

from badminton_tracker.rules.singles_game import Player
from badminton_tracker.services.events import GAME_KEY, SCORE_KEY, SCORES
from badminton_tracker.services.game_service import GameService


class FakeBus:
    def __init__(self, saved=None):
        self.saved = dict(saved or {})
        self.published = []

    def publish(self, channel, event):
        self.published.append((channel, event))

    def save(self, key, value):
        self.saved[key] = value

    def load(self, key):
        return self.saved.get(key)

    def scores(self):
        return [event for channel, event in self.published if channel == SCORES]


class FakeView:
    def __init__(self):
        self.shown = []
        self.spoken = []

    def show(self, game, out_of_bounds, toss_message):
        self.shown.append((game, out_of_bounds, toss_message))

    def speak(self, text):
        self.spoken.append(text)


def landing(side, call="IN", time=0.0):
    return {"type": "landing", "side": side, "call": call, "distance_m": 1.0, "time": time}


def started_service(seed=1, bus=None):
    """A service after the coin toss. random.Random(1) gives Heads: Player A serves."""
    bus = bus or FakeBus()
    view = FakeView()
    service = GameService(bus, view, random.Random(seed))
    service.start()
    service.handle_key("f")
    return service, bus, view


# ----- Starting -----

def test_starts_waiting_for_the_coin_toss():
    bus, view = FakeBus(), FakeView()
    service = GameService(bus, view, random.Random(1))

    service.start()

    assert service.game is None
    assert bus.scores()[-1]["waiting_for_toss"] is True
    assert bus.scores()[-1]["cause"] == "restore"
    assert view.spoken == []


def test_f_flips_the_coin_and_speaks_the_result():
    service, bus, view = started_service(seed=1)

    assert service.game.server == Player.A
    assert view.spoken == ["Heads. Player A serves first."]
    assert bus.scores()[-1]["cause"] == "toss"
    assert bus.scores()[-1]["toss"] == "Heads. Player A serves first."


def test_f_does_nothing_during_a_game():
    service, bus, view = started_service()
    service.on_landing(landing("B"))

    service.handle_key("f")

    assert service.game.score_for(Player.A) == 1


# ----- Landings -----

def test_in_landing_scores_for_the_other_player():
    service, bus, view = started_service()

    service.on_landing(landing("B", "IN"))

    assert service.game.score_for(Player.A) == 1
    event = bus.scores()[-1]
    assert event["cause"] == "landing"
    assert event["score"] == {"A": 1, "B": 0}
    assert event["server"] == "A"
    assert event["serving_side"] == "left"
    assert event["game_over"] is False
    assert view.spoken[-1] == "1, love. Player A serves from the left side."


def test_out_landing_scores_for_that_side_and_says_out():
    service, bus, view = started_service()

    service.on_landing(landing("B", "OUT"))

    assert service.game.score_for(Player.B) == 1
    assert view.shown[-1][1] is True  # out of bounds
    assert view.spoken[-1].startswith("Out of bounds.")


def test_landing_before_the_toss_is_ignored():
    bus, view = FakeBus(), FakeView()
    service = GameService(bus, view, random.Random(1))
    service.start()

    service.on_landing(landing("B"))

    assert service.game is None
    assert len(bus.scores()) == 1


def test_landing_after_game_over_is_not_counted(capsys):
    service, bus, view = started_service()
    for _ in range(21):
        service.on_landing(landing("B"))
    events_before = len(bus.scores())

    service.on_landing(landing("A"))

    assert service.game.score_for(Player.B) == 0
    assert len(bus.scores()) == events_before
    assert "Not counted: the game is over. Press N for a new game." in capsys.readouterr().out


def test_game_over_event_and_call():
    service, bus, view = started_service()

    for _ in range(21):
        service.on_landing(landing("B"))

    assert bus.scores()[-1]["game_over"] is True
    assert bus.scores()[-1]["winner"] == "A"
    assert view.spoken[-1] == "Game. Player A wins, 21, love."


def test_a_score_event_after_every_point():
    service, bus, view = started_service()
    events_before = len(bus.scores())

    for side in ("A", "B", "B", "A", "B"):
        service.on_landing(landing(side))

    assert len(bus.scores()) == events_before + 5


# ----- Keys -----

def test_a_and_b_keys_score_and_say_it_was_a_key():
    service, bus, view = started_service()

    service.handle_key("b")

    assert service.game.score_for(Player.B) == 1
    assert bus.scores()[-1]["cause"] == "key"


def test_key_after_game_over_sends_nothing():
    service, bus, view = started_service()
    for _ in range(21):
        service.handle_key("a")
    events_before = len(bus.scores())

    service.handle_key("a")

    assert len(bus.scores()) == events_before


def test_u_undoes_the_last_point():
    service, bus, view = started_service()
    service.on_landing(landing("B"))
    service.on_landing(landing("A"))

    service.handle_key("u")

    assert service.game.scores == {Player.A: 1, Player.B: 0}
    assert bus.scores()[-1]["cause"] == "undo"
    assert view.spoken[-1] == "1, love. Player A serves from the left side."


def test_u_with_nothing_to_undo_sends_nothing():
    service, bus, view = started_service()
    events_before = len(bus.scores())

    service.handle_key("u")

    assert len(bus.scores()) == events_before


def test_n_goes_back_to_the_coin_toss():
    service, bus, view = started_service()
    service.on_landing(landing("B"))

    service.handle_key("n")

    assert service.game is None
    assert bus.scores()[-1]["cause"] == "new_game"
    assert bus.scores()[-1]["waiting_for_toss"] is True


def test_keys_before_the_toss_do_nothing():
    bus, view = FakeBus(), FakeView()
    service = GameService(bus, view, random.Random(1))
    service.start()

    for key in ("a", "b", "u"):
        service.handle_key(key)

    assert service.game is None
    assert len(bus.scores()) == 1


# ----- Live state in Redis -----

def test_every_change_saves_the_game_and_the_latest_score():
    service, bus, view = started_service()

    service.on_landing(landing("A"))

    assert bus.saved[SCORE_KEY] == bus.scores()[-1]
    assert bus.saved[GAME_KEY]["game"]["scores"] == {"A": 0, "B": 1}


def test_restart_picks_up_the_same_score():
    service, bus, view = started_service()
    for side in ("B", "B", "A", "B"):
        service.on_landing(landing(side))

    restarted = GameService(FakeBus(bus.saved), FakeView(), random.Random(5))
    restarted.start()

    assert restarted.game.scores == service.game.scores
    assert restarted.game.server == service.game.server
    assert restarted.bus.scores()[-1]["cause"] == "restore"
    assert restarted.bus.scores()[-1]["score"] == {"A": 3, "B": 1}


def test_restart_can_undo_points_from_before_it():
    service, bus, view = started_service()
    service.on_landing(landing("B"))
    service.on_landing(landing("A"))

    restarted = GameService(FakeBus(bus.saved), FakeView(), random.Random(5))
    restarted.start()
    restarted.handle_key("u")

    assert restarted.game.scores == {Player.A: 1, Player.B: 0}


def test_restart_before_the_toss_still_waits_for_it():
    bus, view = FakeBus(), FakeView()
    GameService(bus, view, random.Random(1)).start()

    restarted = GameService(FakeBus(bus.saved), FakeView(), random.Random(1))
    restarted.start()

    assert restarted.game is None


def test_restart_shows_the_score_on_the_scoreboard():
    service, bus, view = started_service()
    service.on_landing(landing("B"))

    new_view = FakeView()
    restarted = GameService(FakeBus(bus.saved), new_view, random.Random(5))
    restarted.start()

    game, out_of_bounds, toss = new_view.shown[-1]
    assert game.score_for(Player.A) == 1
