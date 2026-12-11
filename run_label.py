"""Draw boxes around shuttles: python run_label.py

Opens the first frame with no label yet, so you can quit with Q and
pick up where you left off.
"""

from pathlib import Path

from badminton_tracker.dataset.label_screen import label_frames

IMAGES_FOLDER = Path("dataset/images/unlabelled")
LABELS_FOLDER = Path("dataset/labels/unlabelled")


if __name__ == "__main__":
    label_frames(IMAGES_FOLDER, LABELS_FOLDER)
