"""Who wins the rally, from where the shuttle first touched the floor.

    IN on Player B's half   -> Player A wins
    IN on Player A's half   -> Player B wins
    OUT nearest B's half    -> Player B wins
    OUT nearest A's half    -> Player A wins

Like real badminton, any part of the shuttle on a line is IN: given the
shuttle's box at the contact point, it is IN if any part of the box's
bottom edge is inside or on the boundary, and OUT only if all of it is
outside. Exactly on the net line, the half is the one where the shuttle
came to rest.
"""

from typing import NamedTuple

from badminton_tracker.court.geometry import (
    NET_X_M,
    ON_LINE_TOLERANCE_M,
    edge_distance_outside,
    edge_touches_court,
    half_for,
    locate,
    pixel_to_court,
)
from badminton_tracker.rules.singles_game import Player, other_player


class RallyCall(NamedTuple):
    winner: Player
    half: Player  # whose half it touched, or was nearest to if OUT
    is_in: bool
    distance_m: float  # from the contact point to the nearest boundary line
    stop_is_in: bool  # where it stopped, for the printed line only
    stop_distance_m: float


def decide_rally(homography, contact_pixel, stop_pixel, contact_box=None):
    contact = locate(homography, contact_pixel)
    half = contact.half
    if abs(contact.x_m - NET_X_M) <= ON_LINE_TOLERANCE_M:
        half = half_for(locate(homography, stop_pixel).x_m)
    is_in, distance_m = contact.is_in, contact.distance_to_line_m
    if contact_box is not None:
        # The box's bottom edge, in court metres.
        left = pixel_to_court(homography, (contact_box.x1, contact_box.y2))
        right = pixel_to_court(homography, (contact_box.x2, contact_box.y2))
        is_in = edge_touches_court(left, right)
        if not is_in:
            distance_m = edge_distance_outside(left, right)
        elif not contact.is_in:
            distance_m = 0.0  # only part of the shuttle is on the line
    stop = locate(homography, stop_pixel)
    winner = other_player(half) if is_in else half
    return RallyCall(winner, half, is_in, distance_m, stop.is_in, stop.distance_to_line_m)


def _where(is_in, distance_m):
    return f"IN, {distance_m:.1f} m inside" if is_in else f"OUT, {distance_m:.1f} m outside"


def describe_call(call):
    """For example: "Rally to Player A: IN on Player B's half
    (contact: IN, 0.5 m inside; stopped: OUT, 1.2 m outside)." The call is
    made from the contact point."""
    status = "IN" if call.is_in else "OUT"
    return (
        f"Rally to {call.winner.value}: {status} on {call.half.value}'s half "
        f"(contact: {_where(call.is_in, call.distance_m)}; "
        f"stopped: {_where(call.stop_is_in, call.stop_distance_m)})."
    )
