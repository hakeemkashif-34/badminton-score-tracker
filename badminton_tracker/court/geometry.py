"""Map a pixel in the video to a real spot on the singles court.

Court coordinates are in metres, as seen from the camera, which sits
below the bottom edge of the image:

    (0, 0)                      (13.4, 0)
      1 +-----------+-----------+ 2     far sideline
        |  Player A |  Player B |
      4 +-----------+-----------+ 3     near sideline
    (0, 5.18)    net x=6.7     (13.4, 5.18)
                 camera

The 4 corners are clicked in the order 1, 2, 3, 4. A perspective
transform (homography) built from those clicks turns any pixel into
court metres. Everything here is pure: numpy only, no OpenCV or UI.
"""

import math
from dataclasses import dataclass

import numpy as np

from badminton_tracker.rules.singles_game import Player

COURT_LENGTH_M = 13.4
COURT_WIDTH_M = 5.18
NET_X_M = COURT_LENGTH_M / 2

# In click order: far left, far right, near right, near left.
COURT_CORNERS_M = [
    (0.0, 0.0),
    (COURT_LENGTH_M, 0.0),
    (COURT_LENGTH_M, COURT_WIDTH_M),
    (0.0, COURT_WIDTH_M),
]

# A point within this distance of a line is treated as on it, so
# rounding in the homography doesn't call a line shot out.
ON_LINE_TOLERANCE_M = 1e-6


@dataclass(frozen=True)
class CourtPoint:
    x_m: float
    y_m: float
    half: Player
    is_in: bool
    distance_to_line_m: float


def compute_homography(image_points, court_points=COURT_CORNERS_M):
    """3x3 matrix that maps image pixels to court metres.

    Each of the 4 point pairs gives 2 linear equations in the 8 unknown
    matrix entries (the last entry is fixed at 1).
    """
    if len(image_points) != 4 or len(court_points) != 4:
        raise ValueError("Need exactly 4 image points and 4 court points")

    rows = []
    targets = []
    for (u, v), (x, y) in zip(image_points, court_points):
        rows.append([u, v, 1, 0, 0, 0, -u * x, -v * x])
        rows.append([0, 0, 0, u, v, 1, -u * y, -v * y])
        targets.extend([x, y])

    try:
        h = np.linalg.solve(np.array(rows, float), np.array(targets, float))
    except np.linalg.LinAlgError as error:
        raise ValueError("Corners are in a line or repeated; click them again") from error
    return np.append(h, 1.0).reshape(3, 3)


def _apply(matrix, point):
    x, y, w = np.asarray(matrix, float) @ np.array([point[0], point[1], 1.0])
    return (float(x / w), float(y / w))


def pixel_to_court(homography, pixel):
    """Court position (x, y) in metres for an image pixel (px, py)."""
    return _apply(homography, pixel)


def court_to_pixel(homography, court_point):
    """Image pixel for a court position in metres. Used to draw lines."""
    return _apply(np.linalg.inv(homography), court_point)


def half_for(x_m):
    """Player A's half is left of the net, Player B's is right of it."""
    return Player.A if x_m < NET_X_M else Player.B


def is_in(x_m, y_m):
    """Inside the singles court. A point on a line is in."""
    t = ON_LINE_TOLERANCE_M
    return -t <= x_m <= COURT_LENGTH_M + t and -t <= y_m <= COURT_WIDTH_M + t


def distance_to_nearest_line(x_m, y_m):
    """Metres to the closest of the 4 singles boundary lines.

    Inside the court that is the nearest side of the rectangle. Outside,
    it is the distance to the rectangle, so near a corner it is measured
    to the corner itself.
    """
    if is_in(x_m, y_m):
        return max(
            0.0, min(x_m, COURT_LENGTH_M - x_m, y_m, COURT_WIDTH_M - y_m)
        )
    dx = max(0.0 - x_m, 0.0, x_m - COURT_LENGTH_M)
    dy = max(0.0 - y_m, 0.0, y_m - COURT_WIDTH_M)
    return float(np.hypot(dx, dy))


def locate(homography, pixel):
    """Everything about where an image pixel lands on the court."""
    x_m, y_m = pixel_to_court(homography, pixel)
    return CourtPoint(
        x_m=x_m,
        y_m=y_m,
        half=half_for(x_m),
        is_in=is_in(x_m, y_m),
        distance_to_line_m=distance_to_nearest_line(x_m, y_m),
    )


def describe(point):
    """For example: "Player B's half, IN, 0.4 m from the nearest line." """
    status = "IN" if point.is_in else "OUT"
    return (
        f"{point.half.value}'s half, {status}, "
        f"{point.distance_to_line_m:.1f} m from the nearest line."
    )


def metres_outside_court(x_m, y_m):
    """0 on or inside the court, otherwise the distance to its boundary."""
    dx = max(0.0, -x_m, x_m - COURT_LENGTH_M)
    dy = max(0.0, -y_m, y_m - COURT_WIDTH_M)
    return math.hypot(dx, dy)


def edge_touches_court(a, b):
    """True if any part of the segment a-b (court metres) is inside or on
    the boundary of the court. Clips the segment to the court rectangle."""
    t = ON_LINE_TOLERANCE_M
    dx, dy = b[0] - a[0], b[1] - a[1]
    start, end = 0.0, 1.0
    for p, q in ((-dx, a[0] + t), (dx, COURT_LENGTH_M + t - a[0]),
                 (-dy, a[1] + t), (dy, COURT_WIDTH_M + t - a[1])):
        if p == 0:
            if q < 0:
                return False
        elif p < 0:
            start = max(start, q / p)
        else:
            end = min(end, q / p)
    return start <= end


def _point_to_segment(point, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    length_sq = dx * dx + dy * dy
    s = 0.0 if length_sq == 0 else max(0.0, min(1.0, ((point[0] - a[0]) * dx + (point[1] - a[1]) * dy) / length_sq))
    return math.hypot(point[0] - (a[0] + s * dx), point[1] - (a[1] + s * dy))


def edge_distance_outside(a, b):
    """For a segment fully outside the court: how far its closest part is."""
    return min(metres_outside_court(*a), metres_outside_court(*b),
               *(_point_to_segment(corner, a, b) for corner in COURT_CORNERS_M))
