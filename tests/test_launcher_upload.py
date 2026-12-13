"""python run_game.py --upload: when a live game ends with Esc, its
recording, calibration and call pictures go to S3. Off by default."""

from run_game import launcher_args, should_upload, upload_after_game


def test_upload_is_off_by_default():
    detector_args, upload = launcher_args(["--camera", "1"])

    assert upload is False
    assert detector_args == ["--camera", "1"]


def test_upload_flag_is_not_passed_to_the_detector():
    detector_args, upload = launcher_args(["--upload", "--conf", "0.5"])

    assert upload is True
    assert detector_args == ["--conf", "0.5"]


def test_a_live_game_ended_with_esc_is_uploaded():
    assert should_upload(upload=True, detector_args=[], detector_returncode=0) is True


def test_nothing_is_uploaded_without_the_flag():
    assert should_upload(upload=False, detector_args=[], detector_returncode=0) is False


def test_a_replay_is_never_uploaded():
    assert should_upload(upload=True, detector_args=["--video", "recordings/a.mp4"], detector_returncode=0) is False


def test_a_game_that_crashed_is_not_uploaded():
    assert should_upload(upload=True, detector_args=[], detector_returncode=1) is False
    assert should_upload(upload=True, detector_args=[], detector_returncode=None) is False


def test_upload_after_game_uploads_the_new_recording(tmp_path, capsys):
    video = tmp_path / "2026-12-13_18-05-09.mp4"
    video.write_bytes(b"x")
    uploaded = []

    upload_after_game(0, find=lambda started: video,
                      upload=lambda path: uploaded.append(path))

    assert uploaded == [video]


def test_upload_after_game_without_a_recording_says_so(capsys):
    upload_after_game(0, find=lambda started: None, upload=lambda path: None)

    assert "No new recording" in capsys.readouterr().out


def test_a_failed_upload_keeps_the_recording_and_says_how_to_retry(tmp_path, capsys):
    video = tmp_path / "2026-12-13_18-05-09.mp4"
    video.write_bytes(b"x")

    def fail(path):
        raise RuntimeError("no internet")

    upload_after_game(0, find=lambda started: video, upload=fail)

    out = capsys.readouterr().out
    assert video.exists()
    assert "no internet" in out
    assert "run_upload.py" in out
