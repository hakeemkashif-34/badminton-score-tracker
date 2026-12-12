"""Draw boxes around shuttles: python run_label.py

Opens the first frame with no label yet, so you can quit with Q and
pick up where you left off. Each frame starts with the boxes the current
model (models/shuttle.pt at --imgsz 960) finds: Return accepts them,
Backspace removes the last one, and dragging adds more.
"""

from pathlib import Path

from badminton_tracker.dataset.label_screen import label_frames
from badminton_tracker.detector.detector import MODEL_PATH, ShuttleDetector

IMAGES_FOLDER = Path("dataset/images/unlabelled")
LABELS_FOLDER = Path("dataset/labels/unlabelled")
PREFILL_IMAGE_SIZE = 960


if __name__ == "__main__":
    try:
        detector = ShuttleDetector(MODEL_PATH, PREFILL_IMAGE_SIZE)
        print(f"Pre-filling boxes with {MODEL_PATH} at --imgsz {PREFILL_IMAGE_SIZE}.")
        detect = detector.detect
    except FileNotFoundError as error:
        print(f"{error} Labelling without pre-filled boxes.")
        detect = None
    label_frames(IMAGES_FOLDER, LABELS_FOLDER, detect)
