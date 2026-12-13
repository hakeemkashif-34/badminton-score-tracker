"""Coin toss for the first server: Player A = heads, Player B = tails."""

from typing import NamedTuple

from badminton_tracker.rules.singles_game import Player

TOSS_PROMPT = "Press F to flip a coin. Player A = heads, Player B = tails."
SIDE_TO_SERVER = {"Heads": Player.A, "Tails": Player.B}


class CoinToss(NamedTuple):
    side: str  # "Heads" or "Tails"

    @property
    def server(self):
        return SIDE_TO_SERVER[self.side]


def flip_coin(rng):
    """rng is a random.Random, so tests can fix the seed."""
    return CoinToss(rng.choice(["Heads", "Tails"]))


def describe_toss(toss):
    """For example: "Tails. Player B serves first." """
    return f"{toss.side}. {toss.server.value} serves first."


def toss_message_to_show(game, toss_text):
    """The toss result for the scoreboard until the first rally ends, else None."""
    if game is None or toss_text is None or game.history:
        return None
    return toss_text
