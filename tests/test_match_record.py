"""The game service keeps a record of the match as it goes: every call, in
order, with who won the rally. It is saved in Redis after every change (so
the phone can show the report and a restart keeps it), and when the game
ends with Esc it is saved to the match history over gRPC.

The record never changes the score: the score events are the same as before.
"""

import random
from datetime import datetime

from badminton_tracker.rules.singles_game import Player
from badminton_tracker.services.events import LAST_MATCH_KEY, MATCH_KEY
from badminton_tracker.services.game_service import GameService
from test_game_service import FakeBus, FakeView, landing

GAME_DAY = datetime(2026, 12, 12, 21, 53, 57)


class FakeSaver:
    def __init__(self, fail=False):
        self.saved = []
        self.fail = fail

    def save_match(self, match):
        if self.fail:
            raise ConnectionError("match history service isn't running")
        self.saved.append(match)
        return f"match-{len(self.saved)}"


def spot_landing(side, call, x_m, y_m, line=""):
    event = landing(side, call)
    event.update({"x_m": x_m, "y_m": y_m, "line": line})
    return event


def service_after_toss(saver=None, replay=False, bus=None):
    bus = bus or FakeBus()
    service = GameService(bus, FakeView(), random.Random(1), replay=replay, saver=saver,
                          clock=lambda: GAME_DAY)
    service.start()
    if not replay:
        service.handle_key("f")  # Heads: Player A serves
    return service, bus


def test_no_match_before_the_coin_toss():
    bus = FakeBus()
    service = GameService(bus, FakeView(), random.Random(1), clock=lambda: GAME_DAY)
    service.start()

    assert service.current_match() is None


def test_every_call_is_recorded_in_order():
    service, bus = service_after_toss()

    service.on_landing(spot_landing("B", "IN", 9.0, 2.0))
    service.on_landing(spot_landing("B", "OUT", 13.8, 2.0, "back line"))
    service.handle_key("a")

    rallies = service.current_match()["rallies"]
    assert [rally["winner"] for rally in rallies] == ["A", "B", "A"]
    assert rallies[0] == {"number": 1, "winner": "A", "source": "landing", "call": "IN", "side": "B",
                          "has_spot": True, "x_m": 9.0, "y_m": 2.0, "line": ""}
    assert rallies[1]["call"] == "OUT" and rallies[1]["line"] == "back line"
    assert rallies[2] == {"number": 3, "winner": "A", "source": "key", "call": "", "side": "",
                          "has_spot": False, "x_m": 0.0, "y_m": 0.0, "line": ""}


def test_landing_without_a_spot_is_recorded_without_one():
    service, bus = service_after_toss()

    service.on_landing(landing("A", "IN"))

    rally = service.current_match()["rallies"][0]
    assert rally["has_spot"] is False
    assert rally["winner"] == "B"


def test_the_match_has_the_date_and_score():
    service, bus = service_after_toss()
    service.on_landing(landing("B", "IN"))
    service.on_landing(landing("B", "IN"))
    service.on_landing(landing("A", "IN"))

    match = service.current_match()
    assert match["date"] == "2026-12-12T21:53:57"
    assert match["score_a"] == 2 and match["score_b"] == 1
    assert match["winner"] == "" and match["game_over"] is False
    assert match["replay"] is False
    assert match["first_server"] == "A"


def test_the_match_is_saved_in_redis_after_every_change():
    service, bus = service_after_toss()

    service.on_landing(landing("B", "IN"))

    assert bus.saved[MATCH_KEY] == service.current_match()
    assert len(bus.saved[MATCH_KEY]["rallies"]) == 1


def test_undo_takes_the_last_call_off_the_record():
    service, bus = service_after_toss()
    service.on_landing(landing("B", "IN"))
    service.on_landing(landing("A", "IN"))

    service.handle_key("u")

    assert [rally["winner"] for rally in service.current_match()["rallies"]] == ["A"]


def test_a_landing_after_the_game_is_over_is_not_recorded():
    service, bus = service_after_toss()
    for _ in range(21):
        service.on_landing(landing("B", "IN"))

    service.on_landing(landing("A", "IN"))

    match = service.current_match()
    assert len(match["rallies"]) == 21
    assert match["game_over"] is True and match["winner"] == "A"


def test_new_game_starts_a_new_record():
    service, bus = service_after_toss()
    service.on_landing(landing("B", "IN"))

    service.handle_key("n")
    service.handle_key("f")

    assert service.current_match()["rallies"] == []


def test_a_replay_is_marked_as_a_replay():
    service, bus = service_after_toss(replay=True)

    service.on_landing(landing("B", "IN"))

    assert service.current_match()["replay"] is True
    assert service.current_match()["first_server"] == "A"


def test_a_restarted_game_service_keeps_the_record():
    service, bus = service_after_toss()
    service.on_landing(spot_landing("B", "IN", 9.0, 2.0))
    service.on_landing(landing("A", "IN"))

    restarted = GameService(bus, FakeView(), random.Random(7), clock=lambda: datetime(2030, 1, 1))
    restarted.start()
    restarted.on_landing(landing("B", "IN"))

    match = restarted.current_match()
    assert [rally["winner"] for rally in match["rallies"]] == ["A", "B", "A"]
    assert match["date"] == "2026-12-12T21:53:57"  # when the game started


def test_the_record_never_changes_the_score_events():
    plain_bus, recorded_bus = FakeBus(), FakeBus()
    plain = GameService(plain_bus, FakeView(), random.Random(1))
    recorded = GameService(recorded_bus, FakeView(), random.Random(1), saver=FakeSaver(), clock=lambda: GAME_DAY)
    for service in (plain, recorded):
        service.start()
        service.handle_key("f")
        for side, call in [("B", "IN"), ("A", "OUT"), ("A", "IN"), ("B", "OUT")] * 6:
            event = spot_landing(side, call, 1.0, 1.0)
            service.on_landing(event)
        service.handle_key("u")

    assert recorded_bus.scores() == plain_bus.scores()
    assert recorded.game.scores == plain.game.scores


# Esc: save to the match history


def test_esc_saves_the_match_and_tells_the_phones():
    saver = FakeSaver()
    service, bus = service_after_toss(saver=saver)
    service.on_landing(landing("B", "IN"))

    match_id = service.end_match()

    assert match_id == "match-1"
    assert saver.saved == [service.current_match()]
    assert bus.saved[LAST_MATCH_KEY] == "match-1"
    ended = bus.scores()[-1]
    assert ended["cause"] == "end"
    assert ended["match_id"] == "match-1"
    assert ended["score"] == {"A": 1, "B": 0}


def test_esc_before_the_coin_toss_saves_nothing():
    saver = FakeSaver()
    bus = FakeBus()
    service = GameService(bus, FakeView(), random.Random(1), saver=saver)
    service.start()

    assert service.end_match() is None
    assert saver.saved == []


def test_esc_with_no_points_saves_nothing():
    saver = FakeSaver()
    service, bus = service_after_toss(saver=saver)

    assert service.end_match() is None
    assert saver.saved == []


def test_esc_saves_a_replay_too():
    saver = FakeSaver()
    service, bus = service_after_toss(saver=saver, replay=True)
    service.on_landing(landing("B", "IN"))

    service.end_match()

    assert saver.saved[0]["replay"] is True


def test_a_failed_save_says_so_and_still_shows_the_report(capsys):
    service, bus = service_after_toss(saver=FakeSaver(fail=True))
    service.on_landing(landing("B", "IN"))

    assert service.end_match() is None

    assert "isn't running" in capsys.readouterr().out
    assert bus.scores()[-1]["cause"] == "end"
    assert bus.scores()[-1]["match_id"] == ""


def test_esc_without_a_saver_still_ends_the_game():
    service, bus = service_after_toss(saver=None)
    service.on_landing(landing("B", "IN"))

    assert service.end_match() is None
    assert bus.scores()[-1]["cause"] == "end"
