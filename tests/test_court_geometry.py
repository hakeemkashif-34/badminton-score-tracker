"""Mapping a pixel in the video to a spot on the singles court.

Court coordinates are in metres, as seen from the camera:

    (0, 0)                      (13.4, 0)
      1 +-----------+-----------+ 2     far sideline
        |  Player A |  Player B |
      4 +-----------+-----------+ 3     near sideline
    (0, 5.18)    net x=6.7     (13.4, 5.18)
                 camera

The 4 corners are clicked in the order 1, 2, 3, 4.
"""

import numpy as np
import pytest

from badminton_tracker.court.geometry import (
    COURT_CORNERS_M,
    COURT_LENGTH_M,
    COURT_WIDTH_M,
    NET_X_M,
    compute_homography,
    court_to_pixel,
    describe,
    distance_to_nearest_line,
    half_for,
    is_in,
    locate,
    pixel_to_court,
)
from badminton_tracker.rules.singles_game import Player

# Flat view: 100 pixels = 1 metre, court corner 1 at pixel (0, 0).
FLAT_CORNERS_PX = [(0, 0), (1340, 0), (1340, 518), (0, 518)]

# A made-up camera tilt: a known court-to-pixel transform. The far
# sideline looks shorter than the near one, like a real camera view.
TILT_COURT_TO_PIXEL = np.array(
    [
        [90.0, 20.0, 300.0],
        [0.0, 60.0, 200.0],
        [0.0, 0.08, 1.0],
    ]
)


def project(matrix, point):
    x, y, w = matrix @ np.array([point[0], point[1], 1.0])
    return (x / w, y / w)


TILT_CORNERS_PX = [project(TILT_COURT_TO_PIXEL, c) for c in COURT_CORNERS_M]


@pytest.fixture
def flat():
    return compute_homography(FLAT_CORNERS_PX)


@pytest.fixture
def tilted():
    return compute_homography(TILT_CORNERS_PX)


# Court size


def test_court_size_is_real_singles_court():
    assert COURT_LENGTH_M == 13.4
    assert COURT_WIDTH_M == 5.18
    assert NET_X_M == 6.7


def test_corners_are_in_click_order():
    assert COURT_CORNERS_M == [(0.0, 0.0), (13.4, 0.0), (13.4, 5.18), (0.0, 5.18)]


# Pixel to metres


def test_flat_view_100_pixels_is_1_metre(flat):
    assert pixel_to_court(flat, (670, 259)) == pytest.approx((6.7, 2.59))
    assert pixel_to_court(flat, (100, 400)) == pytest.approx((1.0, 4.0))


@pytest.mark.parametrize("corner", range(4))
def test_clicked_corners_map_to_court_corners(tilted, corner):
    assert pixel_to_court(tilted, TILT_CORNERS_PX[corner]) == pytest.approx(
        COURT_CORNERS_M[corner]
    )


@pytest.mark.parametrize(
    "court_point", [(6.7, 2.59), (2.0, 1.0), (11.5, 4.0), (15.0, -1.0), (-0.5, 6.0)]
)
def test_tilted_view_recovers_known_court_points(tilted, court_point):
    pixel = project(TILT_COURT_TO_PIXEL, court_point)

    assert pixel_to_court(tilted, pixel) == pytest.approx(court_point)


def test_court_to_pixel_is_the_reverse(tilted):
    pixel = court_to_pixel(tilted, (3.0, 2.0))

    assert pixel == pytest.approx(project(TILT_COURT_TO_PIXEL, (3.0, 2.0)))
    assert pixel_to_court(tilted, pixel) == pytest.approx((3.0, 2.0))


# Which half


def test_left_half_is_player_a():
    assert half_for(0.5) == Player.A
    assert half_for(6.69) == Player.A


def test_right_half_is_player_b():
    assert half_for(6.71) == Player.B
    assert half_for(13.0) == Player.B


def test_point_on_the_net_counts_as_player_b():
    assert half_for(6.7) == Player.B


def test_out_points_still_get_a_half():
    assert half_for(-2.0) == Player.A
    assert half_for(15.0) == Player.B


# In or out


def test_centre_of_each_half_is_in(tilted):
    a = locate(tilted, project(TILT_COURT_TO_PIXEL, (3.35, 2.59)))
    b = locate(tilted, project(TILT_COURT_TO_PIXEL, (10.05, 2.59)))

    assert a.half == Player.A and a.is_in
    assert b.half == Player.B and b.is_in


@pytest.mark.parametrize(
    "point",
    [
        (5.0, -0.1),  # beyond the far sideline
        (9.0, 5.3),  # beyond the near sideline
        (-0.1, 2.0),  # beyond Player A's back line
        (13.5, 2.0),  # beyond Player B's back line
    ],
)
def test_beyond_each_line_is_out(point):
    assert not is_in(*point)


@pytest.mark.parametrize(
    "point", [(0.0, 2.0), (13.4, 2.0), (5.0, 0.0), (9.0, 5.18), (13.4, 5.18)]
)
def test_on_a_line_is_in(point):
    assert is_in(*point)
    assert distance_to_nearest_line(*point) == pytest.approx(0.0)


def test_on_a_line_is_in_through_the_homography(flat):
    point = locate(flat, (1340, 200))

    assert point.is_in
    assert point.distance_to_line_m == pytest.approx(0.0, abs=1e-6)


# Distance to the nearest line


def test_inside_near_a_sideline():
    assert distance_to_nearest_line(4.0, 0.4) == pytest.approx(0.4)
    assert distance_to_nearest_line(10.0, 4.78) == pytest.approx(0.4)


def test_outside_beyond_a_back_line():
    assert distance_to_nearest_line(13.8, 2.0) == pytest.approx(0.4)
    assert distance_to_nearest_line(-0.4, 3.0) == pytest.approx(0.4)


def test_inside_uses_the_closest_of_the_4_lines():
    # 0.6 m from the near sideline, 1 m from the back line
    assert distance_to_nearest_line(12.4, 4.58) == pytest.approx(0.6)


def test_outside_near_a_corner_measures_to_the_corner():
    # 0.3 m past the back line and 0.4 m past the far sideline
    assert distance_to_nearest_line(13.7, -0.4) == pytest.approx(0.5)


def test_centre_of_court_is_half_the_width_from_a_sideline():
    assert distance_to_nearest_line(6.7, 2.59) == pytest.approx(2.59)


# Full result and message


def test_locate_gives_position_half_in_and_distance(tilted):
    point = locate(tilted, project(TILT_COURT_TO_PIXEL, (11.0, 0.4)))

    assert (point.x_m, point.y_m) == pytest.approx((11.0, 0.4))
    assert point.half == Player.B
    assert point.is_in
    assert point.distance_to_line_m == pytest.approx(0.4)


def test_locate_an_out_point(tilted):
    point = locate(tilted, project(TILT_COURT_TO_PIXEL, (-0.25, 3.0)))

    assert point.half == Player.A
    assert not point.is_in
    assert point.distance_to_line_m == pytest.approx(0.25)


def test_describe_in_point(flat):
    point = locate(flat, (1100, 40))  # (11.0, 0.4)

    assert describe(point) == "Player B's half, IN, 0.4 m from the nearest line."


def test_describe_out_point(flat):
    point = locate(flat, (-30, 300))  # (-0.3, 3.0)

    assert describe(point) == "Player A's half, OUT, 0.3 m from the nearest line."


def test_describe_point_on_a_line(flat):
    point = locate(flat, (500, 0))

    assert describe(point) == "Player A's half, IN, 0.0 m from the nearest line."
