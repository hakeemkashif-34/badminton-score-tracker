"""Frame file names: video name plus frame number, so nothing collides."""

from badminton_tracker.dataset.frames import frame_filename, video_name_from_filename


def test_name_has_video_and_padded_frame_number():
    assert frame_filename("recordings/2026-12-11_19-30-00.mp4", 150) == (
        "2026-12-11_19-30-00__f000150.jpg"
    )


def test_first_frame():
    assert frame_filename("match.mov", 0) == "match__f000000.jpg"


def test_names_sort_in_frame_order():
    names = [frame_filename("match.mp4", i) for i in (1500, 15, 150)]

    assert sorted(names) == [
        "match__f000015.jpg",
        "match__f000150.jpg",
        "match__f001500.jpg",
    ]


def test_same_frame_from_two_videos_gives_different_names():
    assert frame_filename("a.mp4", 30) != frame_filename("b.mp4", 30)


def test_video_name_comes_back_from_the_file_name():
    assert video_name_from_filename("match__f000150.jpg") == "match"


def test_video_name_with_underscores_comes_back():
    assert video_name_from_filename("2026-12-11_19-30-00__f000150.jpg") == (
        "2026-12-11_19-30-00"
    )


def test_label_file_name_works_too():
    assert video_name_from_filename("match__f000150.txt") == "match"
