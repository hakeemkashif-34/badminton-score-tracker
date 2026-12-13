"""Who wins the rally, from where the shuttle stopped.

    IN on Player B's half   -> Player A wins
    IN on Player A's half   -> Player B wins
    OUT nearest B's half    -> Player B wins
    OUT nearest A's half    -> Player A wins

The call is always made from the stopping point. The contact point often
comes from frames where the shuttle is still in the air, so it is only
printed and drawn, for information.

Like real badminton, any part of the shuttle on a line is IN: given the
shuttle's box, it is IN if any part of the box's bottom edge is inside or
on the boundary, and OUT only if all of it is outside.
"""

from typing import NamedTuple

from badminton_tracker.court.geometry import (
    edge_distance_outside,
    edge_touches_court,
    locate,
    pixel_to_court,
)
from badminton_tracker.rules.singles_game import Player, other_player


class RallyCall(NamedTuple):
    winner: Player
    half: Player  # whose half it stopped on, or was nearest to if OUT
    is_in: bool  # where it stopped: the call
    distance_m: float  # from where it stopped to the nearest boundary line
    contact_is_in: bool  # for information only
    contact_distance_m: float


def line_status(homography, pixel, box=None):
    """(is IN, metres from the nearest line) for a floor point, using the
    box's bottom edge if there is one."""
    point = locate(homography, pixel)
    if box is None:
        return point.is_in, point.distance_to_line_m
    left = pixel_to_court(homography, (box.x1, box.y2))
    right = pixel_to_court(homography, (box.x2, box.y2))
    if not edge_touches_court(left, right):
        return False, edge_distance_outside(left, right)
    if not point.is_in:
        return True, 0.0  # only part of the shuttle is on the line
    return True, point.distance_to_line_m


def rally_winner(half, is_in):
    """IN wins the rally for the other player, OUT for the player whose half it was nearest."""
    return other_player(half) if is_in else half


def decide_rally(homography, contact_pixel, stop_pixel, contact_box=None, stop_box=None):
    is_in, distance_m = line_status(homography, stop_pixel, stop_box)
    contact_is_in, contact_distance_m = line_status(homography, contact_pixel, contact_box)
    half = locate(homography, stop_pixel).half
    return RallyCall(rally_winner(half, is_in), half, is_in, distance_m, contact_is_in, contact_distance_m)


def _where(is_in, distance_m):
    return f"IN, {distance_m:.1f} m inside" if is_in else f"OUT, {distance_m:.1f} m outside"


def describe_call(call):
    """For example: "Rally to Player A: IN on Player B's half
    (stopped: IN, 0.4 m inside; contact, for information: OUT, 1.0 m outside)." """
    status = "IN" if call.is_in else "OUT"
    return (
        f"Rally to {call.winner.value}: {status} on {call.half.value}'s half "
        f"(stopped: {_where(call.is_in, call.distance_m)}; "
        f"contact, for information: {_where(call.contact_is_in, call.contact_distance_m)})."
    )
