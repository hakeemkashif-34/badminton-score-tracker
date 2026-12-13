"""OpenCV window for drawing boxes around shuttles, 1 frame at a time.

Each unlabelled frame starts with the boxes the model finds, if a model
is given. Already labelled frames are never opened.

    Click and drag   draw a box (more than 1 is fine)
    Enter            save and next (accepts the model's boxes)
    N                no shuttle: save an empty label and next
    Backspace        remove the last box
    S                skip without saving (comes back next time)
    Q                quit (everything saved so far is kept)
"""

from pathlib import Path

import cv2

from badminton_tracker.camera.display import (
    GREEN,
    RED,
    YELLOW,
    fit_to_window,
    label,
    to_screen,
)
from badminton_tracker.dataset.progress import count_labelled, label_path_for, next_unlabelled
from badminton_tracker.dataset.yolo_labels import is_too_small, write_labels

WINDOW_NAME = "Label shuttles"
BACKSPACE_KEYS = (8, 127)
ENTER_KEYS = (10, 13)
KEYS_HELP = "Drag box   Enter save   N no shuttle   Backspace remove box   S skip   Q quit"


def prefill_boxes(detections):
    """The model's boxes as (x1, y1, x2, y2), leaving out any too small to draw."""
    boxes = [tuple(d.box) for d in detections]
    return [box for box in boxes if not is_too_small(box)]


class LabelScreen:
    def __init__(self, image_path, frame, boxes=None):
        self.image_path = Path(image_path)
        self.frame = frame
        self.height, self.width = frame.shape[:2]
        self.boxes = list(boxes or [])
        self.drag_start = None
        self.drag_end = None
        self.message = None
        self.scale = 1.0

    def on_mouse(self, event, x, y, flags, param):
        point = (x / self.scale, y / self.scale)
        if event == cv2.EVENT_LBUTTONDOWN:
            self.drag_start = self.drag_end = point
        elif event == cv2.EVENT_MOUSEMOVE and self.drag_start is not None:
            self.drag_end = point
        elif event == cv2.EVENT_LBUTTONUP and self.drag_start is not None:
            box = (*self.drag_start, *point)
            if not is_too_small(box):
                self.boxes.append(box)
                self.message = None
            self.drag_start = self.drag_end = None

    def on_key(self, key):
        """What to do next: "save", "no_shuttle", "skip", "quit" or None."""
        if key in (ord("q"), ord("Q")):
            return "quit"
        if key in BACKSPACE_KEYS and self.boxes:
            self.boxes.pop()
        elif key in ENTER_KEYS:
            if self.boxes:
                return "save"
            self.message = "Draw a box first, or press N for no shuttle"
        elif key in (ord("n"), ord("N")):
            self.boxes = []
            return "no_shuttle"
        elif key in (ord("s"), ord("S")):
            return "skip"
        return None

    def render(self, done, total):
        image, self.scale = fit_to_window(self.frame)
        for box in self.boxes:
            cv2.rectangle(
                image, to_screen(box[:2], self.scale), to_screen(box[2:], self.scale), GREEN, 2
            )
        if self.drag_start is not None:
            cv2.rectangle(
                image,
                to_screen(self.drag_start, self.scale),
                to_screen(self.drag_end, self.scale),
                YELLOW,
                1,
            )
        y = 10
        y += label(image, f"{done} / {total} labelled", (10, y), size=0.8, colour=YELLOW, thickness=2)
        y += label(image, f"{self.image_path.name}   boxes: {len(self.boxes)}", (10, y + 4))
        y += label(image, KEYS_HELP, (10, y + 8), size=0.5)
        if self.message:
            label(image, self.message, (10, y + 12), colour=RED)
        return image


def next_screen(images, labels_folder, skipped, detect=None):
    """A screen for the next unlabelled frame, with the model's boxes if
    detect is given, or None when there are none left."""
    while True:
        image_path = next_unlabelled(images, labels_folder, skipped)
        if image_path is None:
            return None
        frame = cv2.imread(str(image_path))
        if frame is None:
            print(f"Can't read {image_path}, skipping")
            skipped.add(image_path)
            continue
        boxes = prefill_boxes(detect(frame)) if detect is not None else []
        return LabelScreen(image_path, frame, boxes)


def label_frames(images_folder, labels_folder, detect=None):
    """Runs the window until every frame is labelled or Q is pressed.
    detect(frame), if given, pre-fills each frame with the model's boxes."""
    images = sorted(Path(images_folder).glob("*.jpg"))
    if not images:
        print(f"No frames in {images_folder}. Run run_extract.py first.")
        return
    skipped = set()
    cv2.namedWindow(WINDOW_NAME)

    try:
        while True:
            screen = next_screen(images, labels_folder, skipped, detect)
            if screen is None:
                break
            cv2.setMouseCallback(WINDOW_NAME, screen.on_mouse)
            done = count_labelled(images, labels_folder)

            while True:
                cv2.imshow(WINDOW_NAME, screen.render(done, len(images)))
                key = cv2.waitKey(20) & 0xFF
                if cv2.getWindowProperty(WINDOW_NAME, cv2.WND_PROP_VISIBLE) < 1:
                    return
                action = screen.on_key(key)
                if action == "quit":
                    return
                if action in ("save", "no_shuttle"):
                    save(screen, labels_folder)
                    break
                if action == "skip":
                    skipped.add(screen.image_path)
                    break
    finally:
        done = count_labelled(images, labels_folder)
        print(f"{done} / {len(images)} labelled. Saved in {labels_folder}")
        cv2.destroyAllWindows()
        cv2.waitKey(1)


def save(screen, labels_folder):
    write_labels(
        label_path_for(screen.image_path, labels_folder),
        screen.boxes,
        screen.width,
        screen.height,
    )
