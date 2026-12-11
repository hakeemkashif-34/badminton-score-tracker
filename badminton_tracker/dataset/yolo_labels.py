"""YOLO label files: one line per box, class 0 = shuttle.

    0 x_center y_center width height

All 4 numbers are divided by the image width or height, so they are
between 0 and 1. A frame with no shuttle gets an empty file.
"""

from pathlib import Path

SHUTTLE_CLASS = 0
MIN_BOX_PX = 4


def box_to_yolo(x1, y1, x2, y2, image_w, image_h):
    """Pixel corners (any drag direction) -> normalized (xc, yc, w, h)."""
    left = min(max(min(x1, x2), 0), image_w)
    right = min(max(max(x1, x2), 0), image_w)
    top = min(max(min(y1, y2), 0), image_h)
    bottom = min(max(max(y1, y2), 0), image_h)
    return (
        (left + right) / 2 / image_w,
        (top + bottom) / 2 / image_h,
        (right - left) / image_w,
        (bottom - top) / image_h,
    )


def yolo_to_box(yolo_box, image_w, image_h):
    """Normalized (xc, yc, w, h) -> pixel (left, top, right, bottom)."""
    xc, yc, w, h = yolo_box
    return (
        (xc - w / 2) * image_w,
        (yc - h / 2) * image_h,
        (xc + w / 2) * image_w,
        (yc + h / 2) * image_h,
    )


def is_too_small(box_px, min_px=MIN_BOX_PX):
    x1, y1, x2, y2 = box_px
    return abs(x2 - x1) < min_px or abs(y2 - y1) < min_px


def format_label_lines(yolo_boxes):
    return "".join(
        f"{SHUTTLE_CLASS} {xc:.6f} {yc:.6f} {w:.6f} {h:.6f}\n"
        for xc, yc, w, h in yolo_boxes
    )


def write_labels(path, boxes_px, image_w, image_h):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    yolo_boxes = [box_to_yolo(*box, image_w, image_h) for box in boxes_px]
    path.write_text(format_label_lines(yolo_boxes))


def read_labels(path):
    """List of (xc, yc, w, h). Missing or empty file gives []."""
    path = Path(path)
    if not path.exists():
        return []
    boxes = []
    for line in path.read_text().splitlines():
        parts = line.split()
        if len(parts) == 5:
            boxes.append(tuple(float(p) for p in parts[1:]))
    return boxes
