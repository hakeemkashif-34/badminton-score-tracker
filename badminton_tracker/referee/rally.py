"""Who wins the rally, from the pixel where the shuttle landed.

    IN on Player B's half   -> Player A wins
    IN on Player A's half   -> Player B wins
    OUT nearest B's half    -> Player B wins
    OUT nearest A's half    -> Player A wins
"""

from typing import NamedTuple

from badminton_tracker.court.geometry import locate
from badminton_tracker.rules.singles_game import Player, other_player


class RallyCall(NamedTuple):
    winner: Player
    half: Player  # whose half the shuttle landed on, or nearest to if OUT
    is_in: bool


def decide_rally(homography, pixel):
    point = locate(homography, pixel)
    winner = other_player(point.half) if point.is_in else point.half
    return RallyCall(winner, point.half, point.is_in)


def describe_call(call):
    """For example: "Rally to Player A: IN on Player B's half." """
    status = "IN" if call.is_in else "OUT"
    return f"Rally to {call.winner.value}: {status} on {call.half.value}'s half."
