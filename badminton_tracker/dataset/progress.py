"""Which frames are labelled, so the tool can pick up where you left off.

A frame counts as labelled once its .txt file exists, even an empty one
(N = no shuttle). Skipped frames (S) save nothing, so they come back the
next time the tool opens.
"""

from pathlib import Path


def label_path_for(image_path, labels_folder):
    return Path(labels_folder) / (Path(image_path).stem + ".txt")


def is_labelled(image_path, labels_folder):
    return label_path_for(image_path, labels_folder).exists()


def count_labelled(images, labels_folder):
    return sum(1 for image in images if is_labelled(image, labels_folder))


def next_unlabelled(images, labels_folder, skipped=()):
    """First image in name order with no label and not skipped. None if all done."""
    for image in sorted(images):
        if image not in skipped and not is_labelled(image, labels_folder):
            return image
    return None
