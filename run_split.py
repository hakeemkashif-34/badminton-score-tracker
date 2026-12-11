"""Split labelled frames into train and val: python run_split.py [--val 0.2]

Copies them into dataset/images/{train,val} and dataset/labels/{train,val}
and writes dataset/data.yaml for Ultralytics YOLO. Safe to run again
after labelling more frames.
"""

import argparse
import sys
from collections import Counter
from pathlib import Path

from badminton_tracker.dataset.frames import video_name_from_filename
from badminton_tracker.dataset.split import write_split

DATASET_FOLDER = Path("dataset")


def describe(names):
    videos = Counter(video_name_from_filename(n) for n in names)
    return ", ".join(f"{v} ({c})" for v, c in sorted(videos.items())) or "none"


def main():
    parser = argparse.ArgumentParser(description="Split labelled frames into train and val")
    parser.add_argument("--val", type=float, default=0.2, help="share for val (default 0.2)")
    args = parser.parse_args()
    if not 0 < args.val < 1:
        sys.exit("--val must be between 0 and 1")

    train, val = write_split(DATASET_FOLDER, args.val)
    if not train and not val:
        sys.exit("No labelled frames yet. Run run_label.py first.")
    print(f"train: {len(train)} frames from {describe(train)}")
    print(f"val:   {len(val)} frames from {describe(val)}")
    print(f"Wrote {DATASET_FOLDER / 'data.yaml'}")


if __name__ == "__main__":
    main()
