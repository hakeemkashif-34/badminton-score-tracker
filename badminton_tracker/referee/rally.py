"""Who wins the rally, from where the shuttle first touched the floor.

    IN on Player B's half   -> Player A wins
    IN on Player A's half   -> Player B wins
    OUT nearest B's half    -> Player B wins
    OUT nearest A's half    -> Player A wins

Exactly on a boundary line is IN. Exactly on the net line, the half is
the one where the shuttle came to rest.
"""

from typing import NamedTuple

from badminton_tracker.court.geometry import NET_X_M, ON_LINE_TOLERANCE_M, half_for, locate
from badminton_tracker.rules.singles_game import Player, other_player


class RallyCall(NamedTuple):
    winner: Player
    half: Player  # whose half it touched, or was nearest to if OUT
    is_in: bool
    distance_m: float  # from the contact point to the nearest boundary line


def decide_rally(homography, contact_pixel, stop_pixel):
    contact = locate(homography, contact_pixel)
    half = contact.half
    if abs(contact.x_m - NET_X_M) <= ON_LINE_TOLERANCE_M:
        half = half_for(locate(homography, stop_pixel).x_m)
    winner = other_player(half) if contact.is_in else half
    return RallyCall(winner, half, contact.is_in, contact.distance_to_line_m)


def describe_call(call):
    """For example: "Rally to Player A: IN on Player B's half (0.1 m inside the line)." """
    status, side = ("IN", "inside") if call.is_in else ("OUT", "outside")
    return (
        f"Rally to {call.winner.value}: {status} on {call.half.value}'s half "
        f"({call.distance_m:.1f} m {side} the line)."
    )
