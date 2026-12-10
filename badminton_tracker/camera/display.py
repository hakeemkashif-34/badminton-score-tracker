"""Shared drawing helpers for the OpenCV windows.

Frames can be 4K, which is bigger than the MacBook screen, so each frame
is shrunk to fit before it is shown. Clicks are divided by the same scale
to get back to full-size video pixels.
"""

import cv2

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


def label(image, text, origin, size=0.6, colour=WHITE, background=DARK, thickness=1):
    """Text on a dark box, so it reads on any video. origin is top-left."""
    (text_w, text_h), baseline = cv2.getTextSize(text, FONT, size, thickness)
    x, y = origin
    pad = 6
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


def status_bar(image, text, recording):
    """Keys and resolution along the bottom, red REC dot at its right end."""
    height, width = image.shape[:2]
    bar_h = 30
    cv2.rectangle(image, (0, height - bar_h), (width, height), DARK, cv2.FILLED)
    cv2.putText(
        image, text, (10, height - 10), FONT, 0.5, WHITE, 1, cv2.LINE_AA
    )
    if recording:
        cv2.circle(image, (width - 65, height - 15), 8, RED, cv2.FILLED)
        cv2.putText(image, "REC", (width - 52, height - 8), FONT, 0.6, RED, 2, cv2.LINE_AA)
