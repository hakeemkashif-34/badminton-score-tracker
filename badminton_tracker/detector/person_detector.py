"""People, from the pretrained COCO model (class 0 is "person").

    people = PersonDetector().detect(frame)

The weights (yolo26n.pt) are downloaded by Ultralytics the first time.
"""

from badminton_tracker.detector.detector import detections_from_arrays

PERSON_MODEL = "yolo26n.pt"
PERSON_CLASS = 0
PERSON_IMAGE_SIZE = 640
PERSON_MIN_CONFIDENCE = 0.5


class PersonDetector:
    def __init__(self, weights=PERSON_MODEL, image_size=PERSON_IMAGE_SIZE,
                 min_confidence=PERSON_MIN_CONFIDENCE, device=None):
        from ultralytics import YOLO

        from badminton_tracker.detector.device import best_device

        self.model = YOLO(weights)
        self.image_size = image_size
        self.min_confidence = min_confidence
        self.device = best_device(device)

    def detect(self, frame):
        """Person boxes in one BGR frame, most confident first."""
        result = self.model.predict(
            frame,
            imgsz=self.image_size,
            conf=self.min_confidence,
            classes=[PERSON_CLASS],
            device=self.device,
            verbose=False,
        )[0]
        boxes = result.boxes
        return detections_from_arrays(boxes.xyxy.cpu().numpy(), boxes.conf.cpu().numpy())
