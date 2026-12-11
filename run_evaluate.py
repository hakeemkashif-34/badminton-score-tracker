"""Check the shuttle model on the val frames: python run_evaluate.py

Prints how many shuttles it found, missed and how many boxes it drew on
something else, then precision, recall and mAP50. Saves example images
with boxes to models/examples/ (green = model, yellow = your label).
"""

import argparse
import shutil
import sys
from pathlib import Path

import cv2

from badminton_tracker.camera.display import GREEN, YELLOW, label
from badminton_tracker.dataset.yolo_labels import read_labels, yolo_to_box
from badminton_tracker.detector.detector import IMAGE_SIZE, MIN_CONFIDENCE, MODEL_PATH, ShuttleDetector
from badminton_tracker.detector.matching import IOU_THRESHOLD, Counts, describe, match_frame, precision, recall

DATA_YAML = Path("dataset/data.yaml")
VAL_IMAGES = Path("dataset/images/val")
VAL_LABELS = Path("dataset/labels/val")
EXAMPLES_FOLDER = Path("models/examples")
EXAMPLE_COUNT = 8


def truth_boxes(image_path, width, height):
    yolo_boxes = read_labels(VAL_LABELS / (image_path.stem + ".txt"))
    return [yolo_to_box(b, width, height) for b in yolo_boxes]


def draw_example(frame, detections, truths, counts):
    image = frame.copy()
    thickness = max(2, image.shape[1] // 640)
    size = image.shape[1] / 1600
    for box in truths:
        x1, y1, x2, y2 = (round(v) for v in box)
        cv2.rectangle(image, (x1 - 4, y1 - 4), (x2 + 4, y2 + 4), YELLOW, thickness)
    for d in detections:
        x1, y1, x2, y2 = (round(v) for v in d.box)
        cv2.rectangle(image, (x1, y1), (x2, y2), GREEN, thickness)
        label(image, f"{d.confidence:.2f}", (x1, max(0, y1 - round(50 * size))), size=size, colour=GREEN)
    label(image, f"found {counts.found}  missed {counts.missed}  false {counts.false_alarms}",
          (10, 10), size=size, thickness=2)
    return image


def pick_examples(results):
    """Up to 8 frames: half with mistakes first, then good ones."""
    wrong = [r for r in results if r[3].missed or r[3].false_alarms]
    right = [r for r in results if not (r[3].missed or r[3].false_alarms)]
    half = EXAMPLE_COUNT // 2
    return (wrong[:half] + right + wrong[half:])[:EXAMPLE_COUNT]


def main():
    parser = argparse.ArgumentParser(description="Measure the shuttle model on the val frames")
    parser.add_argument("--imgsz", type=int, default=IMAGE_SIZE, help=f"image size (default {IMAGE_SIZE})")
    parser.add_argument("--conf", type=float, default=MIN_CONFIDENCE,
                        help=f"lowest confidence that counts as a box (default {MIN_CONFIDENCE})")
    parser.add_argument("--iou", type=float, default=IOU_THRESHOLD,
                        help=f"overlap needed to count as found (default {IOU_THRESHOLD})")
    parser.add_argument("--device", choices=["mps", "cpu"], help="force a device")
    args = parser.parse_args()

    images = sorted(VAL_IMAGES.glob("*.jpg"))
    if not images:
        sys.exit(f"No val frames in {VAL_IMAGES}/. Run run_split.py first.")
    try:
        detector = ShuttleDetector(MODEL_PATH, args.imgsz, args.conf, args.device)
    except FileNotFoundError as error:
        sys.exit(str(error))

    results = []
    total = Counts()
    for path in images:
        frame = cv2.imread(str(path))
        height, width = frame.shape[:2]
        truths = truth_boxes(path, width, height)
        detections = detector.detect(frame)
        counts = match_frame(detections, truths, args.iou)
        total += counts
        results.append((path, frame, (detections, truths), counts))

    empty_frames = sum(1 for r in results if not r[2][1])
    print(f"\n{len(images)} val frames ({empty_frames} with no shuttle on the floor)")
    print(f"At confidence {args.conf} or higher:")
    print(describe(total))
    print(f"Precision {precision(total):.2f}   (of the boxes drawn, share that were shuttles)")
    print(f"Recall    {recall(total):.2f}   (of the shuttles, share it found)")

    metrics = detector.model.val(
        data=str(DATA_YAML.resolve()), split="val", imgsz=args.imgsz,
        device=detector.device, batch=4, workers=2, plots=False, verbose=False,
    )
    print("\nUltralytics scores (at the confidence that works best, so they can differ a bit from above):")
    print(f"Precision {metrics.box.mp:.2f}")
    print(f"Recall    {metrics.box.mr:.2f}")
    print(f"mAP50     {metrics.box.map50:.2f}   (1.00 is perfect)")

    shutil.rmtree(EXAMPLES_FOLDER, ignore_errors=True)
    EXAMPLES_FOLDER.mkdir(parents=True)
    for path, frame, (detections, truths), counts in pick_examples(results):
        cv2.imwrite(str(EXAMPLES_FOLDER / path.name), draw_example(frame, detections, truths, counts))
    print(f"\nSaved examples to {EXAMPLES_FOLDER}/ (green = model, yellow = your label)")


if __name__ == "__main__":
    main()
