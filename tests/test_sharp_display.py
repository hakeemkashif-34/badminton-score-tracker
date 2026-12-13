"""Sizing the camera picture so it is sharp on a Retina screen.

Window sizes are in screen points. A Retina MacBook has 2 real pixels
per point, so a 960 x 540 point window can show 1920 x 1080 pixels.
"""

import numpy as np
import pytest

from badminton_tracker.camera.display import fit_for_window, render_fit, screen_px

UHD = (3840, 2160)
FULL_HD = (1920, 1080)


def test_4k_frame_is_shrunk_to_the_window_real_pixels():
    fit = fit_for_window(UHD, (960, 540), pixels_per_point=2)

    assert fit.canvas_size == (1920, 1080)
    assert fit.scale == pytest.approx(0.5)
    assert fit.offset == (0, 0)
    assert fit.ui_scale == pytest.approx(2.0)


def test_frame_that_already_fits_is_not_resized():
    fit = fit_for_window(FULL_HD, (960, 540), pixels_per_point=2)

    assert fit.scale == 1.0
    assert fit.canvas_size == (1920, 1080)


def test_small_frame_is_never_enlarged():
    fit = fit_for_window((1280, 720), (960, 540), pixels_per_point=2)

    assert fit.scale == 1.0
    assert fit.canvas_size == (1280, 720)
    assert fit.ui_scale == pytest.approx(1280 / 960)


def test_wider_window_gets_black_bars_at_the_sides():
    fit = fit_for_window(UHD, (1200, 540), pixels_per_point=2)

    assert fit.scale == pytest.approx(0.5)
    assert fit.canvas_size == (2400, 1080)
    assert fit.offset == (240, 0)


def test_taller_window_gets_black_bars_top_and_bottom():
    fit = fit_for_window(UHD, (960, 720), pixels_per_point=2)

    assert fit.scale == pytest.approx(0.5)
    assert fit.canvas_size == (1920, 1440)
    assert fit.offset == (0, 180)


def test_frame_point_to_canvas():
    fit = fit_for_window(UHD, (1200, 540), pixels_per_point=2)

    assert fit.to_canvas((1000, 400)) == (240 + 500, 200)


def test_2_screen_pixels_on_a_retina_canvas():
    fit = fit_for_window(UHD, (960, 540), pixels_per_point=2)

    assert screen_px(2, fit) == 4


def test_screen_px_is_at_least_1():
    fit = fit_for_window((640, 360), (1280, 720), pixels_per_point=2)

    assert screen_px(1, fit) == 1


def test_render_places_the_frame_on_the_canvas():
    frame = np.full((2160, 3840, 3), 200, np.uint8)
    fit = fit_for_window(UHD, (1200, 540), pixels_per_point=2)

    canvas = render_fit(frame, fit)

    assert canvas.shape == (1080, 2400, 3)
    assert canvas[540, 10].tolist() == [0, 0, 0]  # black bar
    assert canvas[540, 1200].tolist() == [200, 200, 200]  # picture


def test_2_and_a_half_screen_pixels_on_a_retina_canvas():
    fit = fit_for_window(UHD, (960, 540), pixels_per_point=2)

    assert screen_px(2.5, fit) == 5
