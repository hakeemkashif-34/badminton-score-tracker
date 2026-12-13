"""Uploading a recording, its calibration file and its call pictures to S3.

A fake S3 client stands in for boto3, so these tests need no AWS account.
"""

import os
from datetime import datetime
from pathlib import Path

import pytest

from badminton_tracker.cloud.storage import (
    BUCKET_ENV,
    REGION,
    BucketNotFound,
    bucket_name,
    call_pictures_for,
    newest_recording_since,
    recording_uploads,
    upload_recording,
)


class FakeS3:
    def __init__(self):
        self.uploaded = []

    def upload_file(self, filename, bucket, key):
        assert Path(filename).exists()
        self.uploaded.append((Path(filename).name, bucket, key))


def touch(path, when=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x")
    if when is not None:
        stamp = when.timestamp()
        os.utime(path, (stamp, stamp))
    return path


@pytest.fixture
def recordings(tmp_path):
    """A 10 minute game started at 18:05:09, with 2 calls in it, and calls from other games."""
    folder = tmp_path / "recordings"
    video = touch(folder / "2026-12-13_18-05-09.mp4", when=datetime(2026, 12, 13, 18, 15, 9))
    touch(folder / "2026-12-13_18-05-09.calibration.json")
    calls = folder / "calls"
    touch(calls / "2026-12-13_17-59-00.jpg")  # an earlier game
    touch(calls / "2026-12-13_18-06-30.jpg")
    touch(calls / "2026-12-13_18-14-50.jpg")
    touch(calls / "2026-12-13_19-00-00.jpg")  # a later game
    touch(calls / "notes.txt")
    return video


def test_region_is_us_east_2():
    assert REGION == "us-east-2"


def test_call_pictures_are_the_ones_taken_during_the_recording(recordings):
    pictures = call_pictures_for(recordings, recordings.parent / "calls")

    assert [p.name for p in pictures] == ["2026-12-13_18-06-30.jpg", "2026-12-13_18-14-50.jpg"]


def test_a_recording_with_an_odd_name_has_no_call_pictures(tmp_path):
    video = touch(tmp_path / "match.mp4")
    touch(tmp_path / "calls" / "2026-12-13_18-06-30.jpg")

    assert call_pictures_for(video, tmp_path / "calls") == []


def test_uploads_go_in_one_folder_per_recording(recordings):
    uploads = recording_uploads(recordings, recordings.parent / "calls")

    assert [key for _, key in uploads] == [
        "recordings/2026-12-13_18-05-09/2026-12-13_18-05-09.mp4",
        "recordings/2026-12-13_18-05-09/2026-12-13_18-05-09.calibration.json",
        "recordings/2026-12-13_18-05-09/calls/2026-12-13_18-06-30.jpg",
        "recordings/2026-12-13_18-05-09/calls/2026-12-13_18-14-50.jpg",
    ]


def test_a_missing_calibration_file_is_skipped(recordings):
    (recordings.parent / "2026-12-13_18-05-09.calibration.json").unlink()

    keys = [key for _, key in recording_uploads(recordings, recordings.parent / "calls")]

    assert not any(key.endswith(".calibration.json") for key in keys)


def test_upload_sends_every_file_to_the_bucket(recordings, capsys):
    s3 = FakeS3()

    keys = upload_recording(recordings, s3, "my-bucket", recordings.parent / "calls")

    assert len(keys) == 4
    assert all(bucket == "my-bucket" for _, bucket, _ in s3.uploaded)
    assert "s3://my-bucket/recordings/2026-12-13_18-05-09/" in capsys.readouterr().out


def test_upload_of_a_missing_recording_fails(tmp_path):
    with pytest.raises(FileNotFoundError):
        upload_recording(tmp_path / "nothing.mp4", FakeS3(), "my-bucket")


def test_bucket_name_from_the_environment():
    assert bucket_name({BUCKET_ENV: "from-env"}, run=None) == "from-env"


def test_bucket_name_from_terraform():
    class Done:
        returncode = 0
        stdout = "badminton-score-tracker-123456789012\n"

    calls = []

    def run(command, **kwargs):
        calls.append(command)
        return Done()

    assert bucket_name({}, run=run) == "badminton-score-tracker-123456789012"
    assert calls[0][:2] == ["terraform", "-chdir=terraform"]
    assert calls[0][-2:] == ["-raw", "bucket_name"]


def test_bucket_name_says_what_to_do_when_terraform_has_none():
    class Failed:
        returncode = 1
        stdout = ""

    with pytest.raises(BucketNotFound, match="terraform"):
        bucket_name({}, run=lambda command, **kwargs: Failed())


def test_bucket_name_when_terraform_is_not_installed():
    def run(command, **kwargs):
        raise FileNotFoundError("terraform")

    with pytest.raises(BucketNotFound):
        bucket_name({}, run=run)


def test_newest_recording_made_since_the_game_started(tmp_path):
    started = datetime(2026, 12, 13, 18, 0, 0)
    touch(tmp_path / "2026-12-12_10-00-00.mp4", when=datetime(2026, 12, 12, 10, 30))
    newest = touch(tmp_path / "2026-12-13_18-05-09.mp4", when=datetime(2026, 12, 13, 18, 15))

    assert newest_recording_since(started.timestamp(), tmp_path) == newest


def test_no_recording_since_the_game_started(tmp_path):
    touch(tmp_path / "2026-12-12_10-00-00.mp4", when=datetime(2026, 12, 12, 10, 30))

    assert newest_recording_since(datetime(2026, 12, 13).timestamp(), tmp_path) is None
    assert newest_recording_since(0, tmp_path / "missing") is None
