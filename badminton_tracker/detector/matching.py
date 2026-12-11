"""Compare predicted boxes with the labelled shuttles in a frame.

A prediction finds a shuttle when their IoU (overlap area divided by
combined area) is at least 0.5, the same rule mAP50 uses. Predictions
are matched most confident first, and each shuttle is found at most once.
"""

from typing import NamedTuple

IOU_THRESHOLD = 0.5


class Counts(NamedTuple):
    found: int = 0
    missed: int = 0
    false_alarms: int = 0

    def __add__(self, other):
        return Counts(*(a + b for a, b in zip(self, other)))

    @property
    def shuttles(self):
        return self.found + self.missed


def iou(a, b):
    """Overlap of 2 boxes (left, top, right, bottom), 0 to 1."""
    width = min(a[2], b[2]) - max(a[0], b[0])
    height = min(a[3], b[3]) - max(a[1], b[1])
    if width <= 0 or height <= 0:
        return 0.0
    overlap = width * height
    area_a = (a[2] - a[0]) * (a[3] - a[1])
    area_b = (b[2] - b[0]) * (b[3] - b[1])
    return overlap / (area_a + area_b - overlap)


def match_frame(detections, truth_boxes, iou_threshold=IOU_THRESHOLD):
    """Counts for one frame. truth_boxes are pixel (left, top, right, bottom)."""
    unmatched = list(truth_boxes)
    found = false_alarms = 0
    for detection in sorted(detections, key=lambda d: d.confidence, reverse=True):
        overlaps = [iou(detection.box, truth) for truth in unmatched]
        if overlaps and max(overlaps) >= iou_threshold:
            unmatched.pop(overlaps.index(max(overlaps)))
            found += 1
        else:
            false_alarms += 1
    return Counts(found, len(unmatched), false_alarms)


def precision(counts):
    """Share of drawn boxes that really were shuttles."""
    drawn = counts.found + counts.false_alarms
    return counts.found / drawn if drawn else 0.0


def recall(counts):
    """Share of labelled shuttles the model found."""
    return counts.found / counts.shuttles if counts.shuttles else 0.0


def _plural(n, word, plural=None):
    return f"{n} {word if n == 1 else (plural or word + 's')}"


def describe(counts):
    return "\n".join([
        f"Found {counts.found} of {_plural(counts.shuttles, 'shuttle')}.",
        f"Missed {counts.missed}.",
        f"Drew {_plural(counts.false_alarms, 'box', 'boxes')} on something that wasn't a shuttle.",
    ])
