"""Shared drawing helpers for the OpenCV windows.

Frames can be 4K, which is bigger than the MacBook screen, so each frame
is shrunk to fit before it is shown. Clicks are divided by the same scale
to get back to full-size video pixels.
"""

from typing import NamedTuple

import cv2
import numpy as np

WINDOW_MAX_SIZE = (1280, 720)
FONT = cv2.FONT_HERSHEY_SIMPLEX

WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
DARK = (30, 30, 30)
YELLOW = (0, 220, 255)
GREEN = (80, 220, 80)
RED = (60, 60, 230)
CYAN = (230, 200, 0)

# Player colours match the scoreboard: A blue, B orange (BGR order).
PLAYER_A_COLOUR = (235, 140, 40)
PLAYER_B_COLOUR = (40, 140, 245)


def fit_to_window(frame, max_size=WINDOW_MAX_SIZE):
    """(shrunk copy of frame, scale). Scale is 1 if it already fits."""
    height, width = frame.shape[:2]
    scale = min(1.0, max_size[0] / width, max_size[1] / height)
    if scale == 1.0:
        return frame.copy(), 1.0
    size = (round(width * scale), round(height * scale))
    return cv2.resize(frame, size, interpolation=cv2.INTER_AREA), scale


def to_screen(point, scale):
    return (round(point[0] * scale), round(point[1] * scale))


class Fit(NamedTuple):
    """How a frame is placed on the picture sent to a resizable window."""

    canvas_size: tuple  # (width, height) of the picture, in pixels
    scale: float  # frame pixels -> canvas pixels
    offset: tuple  # top-left of the frame on the canvas
    ui_scale: float  # canvas pixels per screen point

    def to_canvas(self, point):
        return (round(self.offset[0] + point[0] * self.scale),
                round(self.offset[1] + point[1] * self.scale))


def fit_for_window(frame_size, window_points, pixels_per_point=2):
    """Size the picture to the window's real pixels, so it isn't stretched.

    A Retina screen has 2 pixels per point. The frame is shrunk to fit
    (never enlarged), then padded with black to the window's shape, so
    the window shows it without blurring or squashing.
    """
    frame_w, frame_h = frame_size
    window_w, window_h = window_points
    target_w, target_h = window_w * pixels_per_point, window_h * pixels_per_point
    scale = min(1.0, target_w / frame_w, target_h / frame_h)
    image_w, image_h = round(frame_w * scale), round(frame_h * scale)
    canvas_w = max(image_w, round(image_h * window_w / window_h))
    canvas_h = max(image_h, round(image_w * window_h / window_w))
    offset = ((canvas_w - image_w) // 2, (canvas_h - image_h) // 2)
    return Fit((canvas_w, canvas_h), scale, offset, canvas_w / window_w)


def render_fit(frame, fit):
    """The frame resized and placed on a black canvas, as fit says."""
    canvas_w, canvas_h = fit.canvas_size
    frame_h, frame_w = frame.shape[:2]
    image_w, image_h = round(frame_w * fit.scale), round(frame_h * fit.scale)
    if fit.scale == 1.0:
        image = frame
    else:
        image = cv2.resize(frame, (image_w, image_h), interpolation=cv2.INTER_AREA)
    if (image_w, image_h) == (canvas_w, canvas_h):
        return image.copy()
    canvas = np.zeros((canvas_h, canvas_w, 3), np.uint8)
    x, y = fit.offset
    canvas[y : y + image_h, x : x + image_w] = image
    return canvas


def screen_px(pixels, fit):
    """Canvas pixels that look like this many pixels on screen."""
    return max(1, round(pixels * fit.ui_scale))


def label(image, text, origin, size=0.6, colour=WHITE, background=DARK, thickness=1, ui_scale=1.0):
    """Text on a dark box, so it reads on any video. origin is top-left."""
    size *= ui_scale
    thickness = max(1, round(thickness * ui_scale))
    (text_w, text_h), baseline = cv2.getTextSize(text, FONT, size, thickness)
    x, y = origin
    pad = round(6 * ui_scale)
    cv2.rectangle(
        image,
        (x, y),
        (x + text_w + 2 * pad, y + text_h + baseline + 2 * pad),
        background,
        cv2.FILLED,
    )
    cv2.putText(
        image, text, (x + pad, y + pad + text_h), FONT, size, colour, thickness, cv2.LINE_AA
    )
    return text_h + baseline + 2 * pad


def status_bar(image, text, recording, ui_scale=1.0):
    """Keys and resolution along the bottom, red REC dot at its right end."""
    height, width = image.shape[:2]
    bar_h = round(30 * ui_scale)
    cv2.rectangle(image, (0, height - bar_h), (width, height), DARK, cv2.FILLED)
    cv2.putText(
        image, text, (round(10 * ui_scale), height - round(10 * ui_scale)), FONT,
        0.5 * ui_scale, WHITE, max(1, round(ui_scale)), cv2.LINE_AA
    )
    if recording:
        cv2.circle(image, (width - 65, height - 15), 8, RED, cv2.FILLED)
        cv2.putText(image, "REC", (width - 52, height - 8), FONT, 0.6, RED, 2, cv2.LINE_AA)
