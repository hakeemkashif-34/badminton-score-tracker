"""Who wins the rally, from where the shuttle first touched the floor.

    IN on Player B's half   -> Player A wins
    IN on Player A's half   -> Player B wins
    OUT nearest B's half    -> Player B wins
    OUT nearest A's half    -> Player A wins

The call is made from the contact point or the stopping point, chosen by
the direction between them in the picture:

1. Contact mainly ABOVE the stopping point (farther from the camera): the
   shuttle was still in the air, so the stopping point is used.
2. Contact mainly sideways (or below): a real slide, so the contact point
   is used.
3. Contact close to the stopping point (within 15 px or one box size):
   the stopping point is used.

Like real badminton, any part of the shuttle on a line is IN: given the
shuttle's box, it is IN if any part of the box's bottom edge is inside or
on the boundary, and OUT only if all of it is outside. Exactly on the net
line, the half is the one where the shuttle came to rest.
"""

import math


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
from badminton_tracker.referee.still_tracker import STILL_TOLERANCE_PX, box_size
from badminton_tracker.rules.singles_game import Player, other_player

CLOSE_BY_PX = STILL_TOLERANCE_PX


class RallyCall(NamedTuple):
    winner: Player
    half: Player  # whose half it touched, or was nearest to if OUT
    is_in: bool  # from the point used for the call
    distance_m: float  # from the point used to the nearest boundary line
    contact_is_in: bool
    contact_distance_m: float
    stop_is_in: bool
    stop_distance_m: float
    used: str  # "contact" or "stopped"
    reason: str


def choose_point(contact_pixel, stop_pixel, contact_box=None):
    """("contact" or "stopped", why), from the direction between them."""
    dx = contact_pixel[0] - stop_pixel[0]
    dy = contact_pixel[1] - stop_pixel[1]  # negative: contact is above
    close_by = max(CLOSE_BY_PX, box_size(contact_box) if contact_box is not None else 0)
    if math.hypot(dx, dy) <= close_by:
        return "stopped", "contact close by"
    if -dy > abs(dx):
        return "stopped", "in-air contact ignored"
    return "contact", "slide"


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


def decide_rally(homography, contact_pixel, stop_pixel, contact_box=None, stop_box=None):
    used, reason = choose_point(contact_pixel, stop_pixel, contact_box)
    contact_is_in, contact_distance_m = line_status(homography, contact_pixel, contact_box)
    stop_is_in, stop_distance_m = line_status(homography, stop_pixel, stop_box)
    if used == "contact":
        pixel, is_in, distance_m = contact_pixel, contact_is_in, contact_distance_m
    else:
        pixel, is_in, distance_m = stop_pixel, stop_is_in, stop_distance_m
    point = locate(homography, pixel)
    half = point.half
    if abs(point.x_m - NET_X_M) <= ON_LINE_TOLERANCE_M:
        half = half_for(locate(homography, stop_pixel).x_m)
    winner = other_player(half) if is_in else half
    return RallyCall(winner, half, is_in, distance_m, contact_is_in, contact_distance_m,
                     stop_is_in, stop_distance_m, used, reason)


def _where(is_in, distance_m):
    return f"IN, {distance_m:.1f} m inside" if is_in else f"OUT, {distance_m:.1f} m outside"


def describe_call(call):
    """For example: "Rally to Player A: IN on Player B's half (contact: OUT,
    1.0 m outside; stopped: IN, 0.4 m inside; used: stopped, in-air contact ignored)." """
    status = "IN" if call.is_in else "OUT"
    return (
        f"Rally to {call.winner.value}: {status} on {call.half.value}'s half "
        f"(contact: {_where(call.contact_is_in, call.contact_distance_m)}; "
        f"stopped: {_where(call.stop_is_in, call.stop_distance_m)}; "
        f"used: {call.used}, {call.reason})."
    )
