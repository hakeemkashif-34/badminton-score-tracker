"""Coin toss for the first server: Player A = heads, Player B = tails."""

import random

from badminton_tracker.referee.coin_toss import (
    TOSS_PROMPT,
    CoinToss,
    describe_toss,
    flip_coin,
)
from badminton_tracker.rules.singles_game import Player


def test_heads_is_player_a():
    assert CoinToss("Heads").server == Player.A


def test_tails_is_player_b():
    assert CoinToss("Tails").server == Player.B


def test_same_seed_gives_same_flips():
    first = [flip_coin(random.Random(7)) for _ in range(5)]
    second = [flip_coin(random.Random(7)) for _ in range(5)]

    assert first == second


def test_fixed_seed_flips():
    rng = random.Random(42)

    sides = [flip_coin(rng).side for _ in range(6)]

    assert sides == ["Heads", "Heads", "Tails", "Heads", "Heads", "Heads"]


def test_both_sides_come_up():
    rng = random.Random(1)

    sides = {flip_coin(rng).side for _ in range(50)}

    assert sides == {"Heads", "Tails"}


def test_coin_is_roughly_fair():
    rng = random.Random(2026)

    heads = sum(flip_coin(rng).side == "Heads" for _ in range(1000))

    assert 450 <= heads <= 550


def test_describe_tails():
    assert describe_toss(CoinToss("Tails")) == "Tails. Player B serves first."


def test_describe_heads():
    assert describe_toss(CoinToss("Heads")) == "Heads. Player A serves first."


def test_prompt():
    assert TOSS_PROMPT == "Press F to flip a coin. Player A = heads, Player B = tails."
