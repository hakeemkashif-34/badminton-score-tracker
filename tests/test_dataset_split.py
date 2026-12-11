"""Splitting labelled frames into train and val, 80/20.

Frames from the same video stay together, so the model is checked on
footage it hasn't seen.
"""

from badminton_tracker.dataset.frames import frame_filename, video_name_from_filename
from badminton_tracker.dataset.split import make_data_yaml, split_by_video, write_split


def frames(video, count, every=15):
    return [frame_filename(video + ".mp4", i * every) for i in range(count)]


def videos_in(names):
    return {video_name_from_filename(n) for n in names}


def test_frames_from_one_video_never_end_up_in_both():
    names = frames("a", 40) + frames("b", 30) + frames("c", 20) + frames("d", 10)

    train, val = split_by_video(names)

    assert videos_in(train).isdisjoint(videos_in(val))
    assert sorted(train + val) == sorted(names)


def test_about_20_percent_goes_to_val():
    names = frames("a", 40) + frames("b", 30) + frames("c", 20) + frames("d", 10)

    train, val = split_by_video(names)

    assert 10 <= len(val) <= 30


def test_train_is_never_empty_with_two_videos():
    names = frames("a", 5) + frames("b", 5)

    train, val = split_by_video(names)

    assert train
    assert val
    assert videos_in(train).isdisjoint(videos_in(val))


def test_one_video_puts_its_last_frames_in_val():
    names = frames("only", 10)

    train, val = split_by_video(names)

    assert len(val) == 2
    assert sorted(val) == sorted(names)[-2:]
    assert sorted(train) == sorted(names)[:-2]


def test_split_is_the_same_every_time():
    names = frames("a", 40) + frames("b", 30) + frames("c", 20)

    assert split_by_video(names) == split_by_video(list(reversed(names)))


def test_empty_list_gives_empty_split():
    assert split_by_video([]) == ([], [])


def test_data_yaml_points_at_train_and_val(tmp_path):
    text = make_data_yaml(tmp_path)

    assert f"path: {tmp_path.resolve()}" in text
    assert "train: images/train" in text
    assert "val: images/val" in text
    assert "0: shuttle" in text


def make_unlabelled(dataset, video, count, labelled):
    images = dataset / "images" / "unlabelled"
    labels = dataset / "labels" / "unlabelled"
    images.mkdir(parents=True, exist_ok=True)
    labels.mkdir(parents=True, exist_ok=True)
    for i, name in enumerate(frames(video, count)):
        (images / name).write_bytes(b"jpg")
        if i < labelled:
            (labels / name.replace(".jpg", ".txt")).write_text("0 0.5 0.5 0.01 0.01\n")


def files(folder):
    return sorted(p.name for p in folder.iterdir()) if folder.exists() else []


def test_write_split_copies_only_labelled_frames(tmp_path):
    make_unlabelled(tmp_path, "a", 10, labelled=8)
    make_unlabelled(tmp_path, "b", 4, labelled=2)

    write_split(tmp_path)

    train_images = files(tmp_path / "images" / "train")
    val_images = files(tmp_path / "images" / "val")
    assert len(train_images) + len(val_images) == 10
    assert [n.replace(".jpg", ".txt") for n in train_images] == files(
        tmp_path / "labels" / "train"
    )
    assert [n.replace(".jpg", ".txt") for n in val_images] == files(
        tmp_path / "labels" / "val"
    )
    assert (tmp_path / "data.yaml").exists()


def test_running_split_twice_does_not_duplicate(tmp_path):
    make_unlabelled(tmp_path, "a", 10, labelled=10)
    make_unlabelled(tmp_path, "b", 5, labelled=5)

    write_split(tmp_path)
    write_split(tmp_path)

    total = len(files(tmp_path / "images" / "train")) + len(
        files(tmp_path / "images" / "val")
    )
    assert total == 15


def test_split_leaves_unlabelled_folder_alone(tmp_path):
    make_unlabelled(tmp_path, "a", 6, labelled=3)

    write_split(tmp_path)

    assert len(files(tmp_path / "images" / "unlabelled")) == 6
    assert len(files(tmp_path / "labels" / "unlabelled")) == 3
