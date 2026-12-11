"""Fine-tune YOLO to find shuttles on the floor: python run_train.py [--epochs N] [--imgsz N]

Starts from a small pretrained model (yolo26n.pt, downloaded the first
time), trains on dataset/data.yaml and copies the best weights to
models/shuttle.pt. Uses Apple's GPU (mps) if there is one.
"""

import argparse
import shutil
import sys
from pathlib import Path

from badminton_tracker.detector.detector import IMAGE_SIZE, MODEL_PATH
from badminton_tracker.detector.device import best_device

DATA_YAML = Path("dataset/data.yaml")
BASE_MODEL = "yolo26n.pt"
RUNS_FOLDER = Path("runs").resolve()


def main():
    parser = argparse.ArgumentParser(description="Train the shuttle detector")
    parser.add_argument("--epochs", type=int, default=100, help="passes over the data (default 100)")
    parser.add_argument("--imgsz", type=int, default=IMAGE_SIZE,
                        help=f"training image size in px (default {IMAGE_SIZE})")
    parser.add_argument("--batch", type=int, default=4, help="images per step (default 4, lower if memory runs out)")
    parser.add_argument("--device", choices=["mps", "cpu"], help="force a device (default: mps if available)")
    args = parser.parse_args()

    if not DATA_YAML.exists():
        sys.exit(f"No {DATA_YAML}. Run run_split.py first.")

    from ultralytics import YOLO

    device = best_device(args.device)
    print(f"Training on {device}, {args.epochs} epochs, image size {args.imgsz}")

    model = YOLO(BASE_MODEL)
    model.train(
        data=str(DATA_YAML.resolve()),
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        device=device,
        # 8 GB of RAM: few loader processes, no image cache in memory.
        workers=2,
        cache=False,
        # Stop early if val hasn't improved for 30 epochs.
        patience=30,
        # Small objects: don't shrink frames much, and the floor can be
        # seen from any side, so flip both ways.
        scale=0.25,
        fliplr=0.5,
        flipud=0.5,
        project=str(RUNS_FOLDER),
        name="shuttle",
        exist_ok=True,
        plots=False,
    )

    best = Path(model.trainer.save_dir) / "weights" / "best.pt"
    if not best.exists():
        sys.exit(f"Training finished but {best} was not saved.")
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(best, MODEL_PATH)
    print(f"Saved best weights to {MODEL_PATH}")
    print("Next: python run_evaluate.py")


if __name__ == "__main__":
    main()
