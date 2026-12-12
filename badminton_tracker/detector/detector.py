"""Load the shuttle model and get boxes for a frame.

    detector = ShuttleDetector("models/shuttle.pt")
    for d in detector.detect(frame):
        print(d.box, d.confidence)

Boxes are in the frame's own pixels, most confident first.
"""

from pathlib import Path
from typing import NamedTuple

MODEL_PATH = Path("models/shuttle.pt")

# The shuttle is only 10 to 30 px in a full frame. At 640 a 4K frame is
# shrunk 6 times and the shuttle all but vanishes, so 1280 is the default.
IMAGE_SIZE = 1280
MIN_CONFIDENCE = 0.25


class Detection(NamedTuple):
    x1: float
    y1: float
    x2: float
    y2: float
    confidence: float

    @property
    def box(self):
        return (self.x1, self.y1, self.x2, self.y2)

    @property
    def centre(self):
        return ((self.x1 + self.x2) / 2, (self.y1 + self.y2) / 2)


def detections_from_arrays(xyxy, confidences):
    """Model output (N x 4 corners, N confidences) -> Detections, best first."""
    detections = [
        Detection(*(float(v) for v in box), float(conf))
        for box, conf in zip(xyxy, confidences)
    ]
    return sorted(detections, key=lambda d: d.confidence, reverse=True)


class ShuttleDetector:
    def __init__(self, weights=MODEL_PATH, image_size=IMAGE_SIZE,
                 min_confidence=MIN_CONFIDENCE, device=None):
        weights = Path(weights)
        if not weights.exists():
            raise FileNotFoundError(f"No model at {weights}. Run run_train.py first.")
        from ultralytics import YOLO

        from badminton_tracker.detector.device import best_device

        self.model = YOLO(str(weights))
        self.image_size = image_size
        self.min_confidence = min_confidence
        self.device = best_device(device)

    def detect(self, frame, min_confidence=None):
        """Shuttles in one BGR frame (as OpenCV reads it). min_confidence
        overrides the usual threshold for this frame only."""
        result = self.model.predict(
            frame,
            imgsz=self.image_size,
            conf=self.min_confidence if min_confidence is None else min_confidence,
            device=self.device,
            verbose=False,
        )[0]
        boxes = result.boxes
        return detections_from_arrays(boxes.xyxy.cpu().numpy(), boxes.conf.cpu().numpy())
