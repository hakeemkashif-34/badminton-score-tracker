"""The camera window's title: the recording's date, or Live for the camera."""

from badminton_tracker.referee.window_title import window_title


def test_live_camera():
    assert window_title(None) == "Badminton Live"


def test_recording_date_comes_from_the_file_name():
    assert window_title("recordings/2026-12-11_16-04-07.mp4") == "Badminton Recording, December 11, 2026"


def test_single_digit_day_has_no_leading_zero():
    assert window_title("recordings/2027-01-05_09-30-00.mp4") == "Badminton Recording, January 5, 2027"


def test_file_name_without_a_date():
    assert window_title("clips/rally.mp4") == "Badminton Recording"


def test_impossible_date_is_ignored():
    assert window_title("recordings/2026-13-45_10-00-00.mp4") == "Badminton Recording"
