"""Save and load the 4 clicked court corners as JSON.

The corners only match the video they were clicked on, so the file
also stores the frame size. If the size changes, the calibration is
treated as missing and has to be redone.
"""

import json
from pathlib import Path


def save_calibration(path, corners_px, frame_size):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "frame_size": [int(frame_size[0]), int(frame_size[1])],
        "corners_px": [[float(x), float(y)] for x, y in corners_px],
    }
    path.write_text(json.dumps(data, indent=2))


def load_calibration(path, frame_size):
    """The 4 corners as (x, y) tuples, or None if there's no usable file."""
    try:
        data = json.loads(Path(path).read_text())
        saved_size = tuple(data["frame_size"])
        corners = [(float(x), float(y)) for x, y in data["corners_px"]]
    except (OSError, ValueError, KeyError, TypeError):
        return None

    if saved_size != tuple(frame_size) or len(corners) != 4:
        return None
    return corners
