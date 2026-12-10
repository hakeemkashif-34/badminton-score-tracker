"""Click the 4 corners of the singles court, in a fixed order.

    1 +-----+-----+ 2     1 far left,   2 far right
      |  A  |  B  |       3 near right, 4 near left
    4 +-----+-----+ 3
         camera
"""

import cv2

from badminton_tracker.camera.display import (
    BLACK,
    DARK,
    GREEN,
    WHITE,
    YELLOW,
    label,
    to_screen,
)
from badminton_tracker.court.geometry import compute_homography

CORNER_NAMES = [
    "top-left (far left)",
    "top-right (far right)",
    "bottom-right (near right)",
    "bottom-left (near left)",
]
BACKSPACE_KEYS = (8, 127)
ENTER_KEYS = (10, 13)


class CalibrationScreen:
    name = "calibrate"
    keys_help = "Click corners   Backspace undo   Enter save"

    def __init__(self):
        self.corners = []
        self.error = None

    def on_click(self, x, y):
        if len(self.corners) < 4:
            self.corners.append((x, y))
            self.error = None

    def on_key(self, key):
        """Returns the homography once 4 corners are saved, else None."""
        if key in BACKSPACE_KEYS and self.corners:
            self.corners.pop()
            self.error = None
        elif key in ENTER_KEYS and len(self.corners) == 4:
            try:
                return compute_homography(self.corners)
            except ValueError as error:
                self.error = str(error)
                self.corners = []
        return None

    def render(self, image, scale):
        points = [to_screen(c, scale) for c in self.corners]
        for start, end in zip(points, points[1:]):
            cv2.line(image, start, end, GREEN, 2, cv2.LINE_AA)
        if len(points) == 4:
            cv2.line(image, points[3], points[0], GREEN, 2, cv2.LINE_AA)
        for number, point in enumerate(points, start=1):
            cv2.circle(image, point, 7, YELLOW, cv2.FILLED)
            cv2.circle(image, point, 7, BLACK, 1)
            cv2.putText(
                image, str(number), (point[0] + 10, point[1] - 10),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, YELLOW, 2, cv2.LINE_AA,
            )

        if len(self.corners) < 4:
            n = len(self.corners) + 1
            prompt = f"Click corner {n} of 4: {CORNER_NAMES[n - 1]}"
        else:
            prompt = "All 4 corners set. Enter to save, Backspace to undo."
        y = 10
        y += label(image, "CALIBRATE: click the singles court corners", (10, y))
        label(image, prompt, (10, y + 4), size=0.8, colour=YELLOW, thickness=2)
        if self.error:
            label(image, self.error, (10, y + 50), colour=(80, 80, 255))
        self._draw_corner_guide(image)
        return image

    def _draw_corner_guide(self, image):
        """Small court diagram, top-right, with the next corner in yellow."""
        width = image.shape[1]
        box_w, box_h = 200, 110
        left, top = width - box_w - 10, 10
        cv2.rectangle(image, (left, top), (left + box_w, top + box_h), DARK, cv2.FILLED)
        x0, y0, x1, y1 = left + 30, top + 20, left + box_w - 30, top + 75
        cv2.rectangle(image, (x0, y0), (x1, y1), WHITE, 1)
        mid = (x0 + x1) // 2
        cv2.line(image, (mid, y0), (mid, y1), WHITE, 1)
        cv2.putText(image, "A", (x0 + 25, y0 + 35), cv2.FONT_HERSHEY_SIMPLEX, 0.5, WHITE, 1)
        cv2.putText(image, "B", (mid + 25, y0 + 35), cv2.FONT_HERSHEY_SIMPLEX, 0.5, WHITE, 1)
        cv2.putText(
            image, "camera", (mid - 25, top + box_h - 8),
            cv2.FONT_HERSHEY_SIMPLEX, 0.45, WHITE, 1, cv2.LINE_AA,
        )
        guide = [(x0, y0, -22, -4), (x1, y0, 8, -4), (x1, y1, 8, 14), (x0, y1, -22, 14)]
        for number, (x, y, dx, dy) in enumerate(guide, start=1):
            done = number <= len(self.corners)
            is_next = number == len(self.corners) + 1
            colour = YELLOW if is_next else (GREEN if done else WHITE)
            cv2.circle(image, (x, y), 5 if is_next else 3, colour, cv2.FILLED)
            cv2.putText(
                image, str(number), (x + dx, y + dy),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, colour, 2 if is_next else 1, cv2.LINE_AA,
            )
