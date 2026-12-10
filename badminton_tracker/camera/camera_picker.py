"""Pick the iPhone from the cameras OpenCV can see.

OpenCV only knows cameras by number, so this shows a snapshot from each
one with its number, and you press that number.
"""

import cv2
import numpy as np

from badminton_tracker.camera.display import YELLOW, label

WINDOW = "Pick a camera"
TILE_SIZE = (480, 270)
COLUMNS = 3


def _tile(index, frame):
    tile = cv2.resize(frame, TILE_SIZE, interpolation=cv2.INTER_AREA)
    label(tile, f"Press {index}", (8, 8), size=0.9, colour=YELLOW, thickness=2)
    return tile


def build_grid(cameras):
    """One image with a labelled snapshot per camera."""
    tiles = [_tile(index, frame) for index, frame in cameras]
    blank = np.zeros_like(tiles[0])
    while len(tiles) % COLUMNS and len(tiles) > COLUMNS:
        tiles.append(blank)
    columns = min(COLUMNS, len(tiles))
    rows = [np.hstack(tiles[i : i + columns]) for i in range(0, len(tiles), columns)]
    grid = np.vstack(rows)
    title = np.zeros((50, grid.shape[1], 3), np.uint8)
    label(title, "Press the number of the iPhone camera. Esc to quit.", (8, 8))
    return np.vstack([title, grid])


def pick_camera(cameras):
    """The chosen camera number, or None if Esc or Q was pressed."""
    numbers = {index for index, _ in cameras}
    cv2.imshow(WINDOW, build_grid(cameras))
    try:
        while True:
            key = cv2.waitKey(50) & 0xFF
            if key in (27, ord("q")):
                return None
            if ord("0") <= key <= ord("9") and key - ord("0") in numbers:
                return key - ord("0")
            if cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                return None
    finally:
        cv2.destroyWindow(WINDOW)
