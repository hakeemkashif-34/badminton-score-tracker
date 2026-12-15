"""The numbers in the match report, worked out from the match record."""

from badminton_tracker.report.stats import match_stats


def rally(number, winner, call="", side="", x_m=None, y_m=None, line="", source="landing"):
    has_spot = x_m is not None
    return {"number": number, "winner": winner, "source": source if call else "key", "call": call,
            "side": side, "has_spot": has_spot, "x_m": x_m or 0.0, "y_m": y_m or 0.0, "line": line}


def match(rallies, score_a=None, score_b=None, winner=""):
    a = sum(r["winner"] == "A" for r in rallies) if score_a is None else score_a
    b = sum(r["winner"] == "B" for r in rallies) if score_b is None else score_b
    return {"match_id": "m1", "date": "2026-12-12T21:53:57", "replay": True, "first_server": "A",
            "score_a": a, "score_b": b, "winner": winner, "game_over": bool(winner),
            "rallies": rallies, "recording": ""}


GAME = match([
    rally(1, "A", "IN", "B", 9.0, 2.0),                     # A's shot landed IN
    rally(2, "A", "IN", "B", 10.0, 1.0),                    # A's shot landed IN
    rally(3, "A", "OUT", "A", -0.3, 2.0, "back line"),      # B hit OUT past A's back line
    rally(4, "B", "OUT", "B", 11.0, 5.6, "near sideline"),  # A hit OUT
    rally(5, "B", "IN", "A", 3.0, 3.0),                     # B's shot landed IN
    rally(6, "B", "OUT", "B", 13.9, 2.0, "back line"),      # A hit OUT
    rally(7, "B"),                                          # a point by key
    rally(8, "A", "OUT", "A", 2.0, -0.4, "far sideline"),   # B hit OUT
])


def test_points_won_by_each_player():
    stats = match_stats(GAME)

    assert stats["score"] == {"A": 4, "B": 4}
    assert stats["players"]["A"]["points"] == 4
    assert stats["players"]["B"]["points"] == 4
    assert stats["rallies"] == 8


def test_points_won_by_landing_in():
    stats = match_stats(GAME)

    assert stats["players"]["A"]["won_by_landing_in"] == 2
    assert stats["players"]["B"]["won_by_landing_in"] == 1


def test_points_won_when_the_other_player_hit_out():
    stats = match_stats(GAME)

    assert stats["players"]["A"]["won_by_opponent_out"] == 2
    assert stats["players"]["B"]["won_by_opponent_out"] == 2


def test_points_lost_by_hitting_out_and_which_line():
    stats = match_stats(GAME)

    assert stats["players"]["A"]["lost_by_hitting_out"] == 2
    assert stats["players"]["A"]["out_lines"] == {"near sideline": 1, "back line": 1}
    assert stats["players"]["B"]["lost_by_hitting_out"] == 2
    assert stats["players"]["B"]["out_lines"] == {"back line": 1, "far sideline": 1}


def test_points_by_key_are_counted_on_their_own():
    stats = match_stats(GAME)

    assert stats["players"]["B"]["won_by_key"] == 1
    assert stats["players"]["A"]["won_by_key"] == 0


def test_longest_run_of_points_in_a_row():
    stats = match_stats(GAME)

    assert stats["longest_run"] == {"player": "B", "points": 4}  # rallies 4 to 7


def test_longest_run_tie_goes_to_whoever_got_there_first():
    stats = match_stats(match([rally(1, "B"), rally(2, "B"), rally(3, "A"), rally(4, "A")]))

    assert stats["longest_run"] == {"player": "B", "points": 2}


def test_every_landing_with_a_spot_goes_on_the_court_map():
    stats = match_stats(GAME)

    assert len(stats["landings"]) == 7  # not the key point
    assert stats["landings"][0] == {"x_m": 9.0, "y_m": 2.0, "call": "IN", "side": "B"}
    assert stats["landings"][2]["call"] == "OUT"


def test_winner_and_replay_are_in_the_stats():
    stats = match_stats(match([rally(1, "A", "IN", "B")], winner="A"))

    assert stats["winner"] == "A"
    assert stats["replay"] is True
    assert stats["date"] == "2026-12-12T21:53:57"


def test_empty_match():
    stats = match_stats(match([]))

    assert stats["rallies"] == 0
    assert stats["longest_run"] == {"player": "", "points": 0}
    assert stats["landings"] == []
    assert stats["players"]["A"]["out_lines"] == {}


def test_each_players_longest_run():
    stats = match_stats(GAME)

    assert stats["players"]["A"]["longest_run"] == 3  # rallies 1 to 3
    assert stats["players"]["B"]["longest_run"] == 4  # rallies 4 to 7


def winners(letters):
    return [rally(number, winner) for number, winner in enumerate(letters, start=1)]


def test_turning_points_are_runs_of_3_or_more_and_what_they_did():
    # The part of the game is where the middle of the run falls: the first,
    # middle or last third of the rallies.
    stats = match_stats(GAME)

    assert stats["turning_points"] == [
        {"player": "A", "points": 3, "part": "early", "effect": "took the lead"},
        {"player": "B", "points": 4, "part": "middle", "effect": "took the lead"},
    ]


def test_a_run_can_pull_level_pull_further_ahead_or_cut_the_gap():
    level = match_stats(match(winners("AAABBB")))["turning_points"]
    ahead = match_stats(match(winners("AAABAAA")))["turning_points"]
    gap = match_stats(match(winners("AAAAABBB")))["turning_points"]

    assert level[1] == {"player": "B", "points": 3, "part": "late", "effect": "pulled level"}
    assert ahead[1] == {"player": "A", "points": 3, "part": "late", "effect": "pulled further ahead"}
    assert gap[1] == {"player": "B", "points": 3, "part": "late", "effect": "cut the gap"}


def test_no_turning_points_without_a_run_of_3():
    assert match_stats(match(winners("ABABAA")))["turning_points"] == []
