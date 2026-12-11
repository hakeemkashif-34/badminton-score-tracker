"""Split labelled frames into train and val, and write data.yaml.

Whole videos go to val, so the model is checked on footage it hasn't
seen. With only 1 video, the last 20% of its frames go to val instead,
so near-identical neighbouring frames don't land on both sides.
"""

import shutil
from collections import defaultdict
from pathlib import Path

from badminton_tracker.dataset.frames import video_name_from_filename

VAL_FRACTION = 0.2


def split_by_video(filenames, val_fraction=VAL_FRACTION):
    """(train names, val names), both sorted. Same answer every time."""
    by_video = defaultdict(list)
    for name in sorted(filenames):
        by_video[video_name_from_filename(name)].append(name)
    if not by_video:
        return [], []

    if len(by_video) == 1:
        names = next(iter(by_video.values()))
        val_count = round(len(names) * val_fraction)
        if len(names) > 1:
            val_count = max(val_count, 1)
        cut = len(names) - val_count
        return names[:cut], names[cut:]

    target = len(filenames) * val_fraction
    val_videos = []
    val_count = 0
    # Smallest videos first, stop when one more would move further from 20%.
    for video, names in sorted(by_video.items(), key=lambda item: (len(item[1]), item[0])):
        if len(val_videos) == len(by_video) - 1:
            break
        new_count = val_count + len(names)
        if val_videos and abs(new_count - target) >= abs(val_count - target):
            break
        val_videos.append(video)
        val_count = new_count

    train, val = [], []
    for video, names in by_video.items():
        (val if video in val_videos else train).extend(names)
    return sorted(train), sorted(val)


def make_data_yaml(dataset_folder):
    return (
        f"path: {Path(dataset_folder).resolve()}\n"
        "train: images/train\n"
        "val: images/val\n"
        "names:\n"
        "  0: shuttle\n"
    )


def write_split(dataset_folder, val_fraction=VAL_FRACTION):
    """Copy labelled frames into train/val folders. Returns (train, val) names."""
    dataset_folder = Path(dataset_folder)
    images_in = dataset_folder / "images" / "unlabelled"
    labels_in = dataset_folder / "labels" / "unlabelled"

    labelled = [
        p.name for p in sorted(images_in.glob("*.jpg"))
        if (labels_in / (p.stem + ".txt")).exists()
    ]
    train, val = split_by_video(labelled, val_fraction)

    for part, names in (("train", train), ("val", val)):
        images_out = dataset_folder / "images" / part
        labels_out = dataset_folder / "labels" / part
        for folder in (images_out, labels_out):
            shutil.rmtree(folder, ignore_errors=True)
            folder.mkdir(parents=True)
        for name in names:
            stem = Path(name).stem
            shutil.copy2(images_in / name, images_out / name)
            shutil.copy2(labels_in / (stem + ".txt"), labels_out / (stem + ".txt"))

    (dataset_folder / "data.yaml").write_text(make_data_yaml(dataset_folder))
    return train, val
