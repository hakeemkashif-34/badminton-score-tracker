"""Resume: the labelling tool picks up at the first frame with no label."""

from pathlib import Path

from badminton_tracker.dataset.progress import (
    count_labelled,
    is_labelled,
    label_path_for,
    next_unlabelled,
)

IMAGES = [Path(f"images/clip__f{i:06d}.jpg") for i in (0, 15, 30, 45)]


def make_label(labels_folder, image, text="0 0.5 0.5 0.01 0.01\n"):
    labels_folder.mkdir(parents=True, exist_ok=True)
    label_path_for(image, labels_folder).write_text(text)


def test_label_path_uses_the_image_name_with_txt(tmp_path):
    assert label_path_for(Path("images/clip__f000015.jpg"), tmp_path) == (
        tmp_path / "clip__f000015.txt"
    )


def test_nothing_labelled_yet(tmp_path):
    assert count_labelled(IMAGES, tmp_path) == 0
    assert next_unlabelled(IMAGES, tmp_path) == IMAGES[0]


def test_picks_up_after_the_last_labelled_frame(tmp_path):
    make_label(tmp_path, IMAGES[0])
    make_label(tmp_path, IMAGES[1])

    assert count_labelled(IMAGES, tmp_path) == 2
    assert next_unlabelled(IMAGES, tmp_path) == IMAGES[2]


def test_empty_label_from_no_shuttle_counts_as_done(tmp_path):
    make_label(tmp_path, IMAGES[0], text="")

    assert is_labelled(IMAGES[0], tmp_path)
    assert next_unlabelled(IMAGES, tmp_path) == IMAGES[1]


def test_skipped_frames_are_passed_over_this_session(tmp_path):
    skipped = {IMAGES[0], IMAGES[1]}

    assert next_unlabelled(IMAGES, tmp_path, skipped) == IMAGES[2]
    assert count_labelled(IMAGES, tmp_path) == 0


def test_gap_left_by_a_skip_is_found_next_time(tmp_path):
    make_label(tmp_path, IMAGES[1])
    make_label(tmp_path, IMAGES[2])

    assert next_unlabelled(IMAGES, tmp_path) == IMAGES[0]


def test_all_done_gives_none(tmp_path):
    for image in IMAGES:
        make_label(tmp_path, image)

    assert count_labelled(IMAGES, tmp_path) == 4
    assert next_unlabelled(IMAGES, tmp_path) is None


def test_works_when_labels_folder_does_not_exist_yet(tmp_path):
    folder = tmp_path / "missing"

    assert count_labelled(IMAGES, folder) == 0
    assert next_unlabelled(IMAGES, folder) == IMAGES[0]
