"""Upload a recording, its calibration file and its call pictures to S3.

    s3://<bucket>/recordings/2026-12-13_18-05-09/2026-12-13_18-05-09.mp4
    s3://<bucket>/recordings/2026-12-13_18-05-09/2026-12-13_18-05-09.calibration.json
    s3://<bucket>/recordings/2026-12-13_18-05-09/calls/2026-12-13_18-06-30.jpg

The call pictures of a recording are the ones taken between the start of
the recording (its name) and its end (when the file was last written).
The bucket is the one Terraform made (terraform output bucket_name), or
BADMINTON_S3_BUCKET if set. boto3 uses the AWS login from aws configure.
"""

import os
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

from badminton_tracker.referee.file_names import (
    CALLS_FOLDER,
    RECORDINGS_FOLDER,
    TIME_FORMAT,
    calibration_file_for,
)

REGION = "us-east-2"
BUCKET_ENV = "BADMINTON_S3_BUCKET"
TERRAFORM_FOLDER = Path("terraform")
# A call picture is saved just before the last frames are written, so allow a little.
END_SLACK = timedelta(seconds=5)


class BucketNotFound(Exception):
    pass


def bucket_name(env=None, run=subprocess.run):
    """BADMINTON_S3_BUCKET, or the bucket_name output of terraform/."""
    env = os.environ if env is None else env
    if env.get(BUCKET_ENV):
        return env[BUCKET_ENV]
    help_text = (f"No S3 bucket found. Run 'terraform -chdir={TERRAFORM_FOLDER} apply' first, "
                 f"or set {BUCKET_ENV}.")
    try:
        result = run(["terraform", f"-chdir={TERRAFORM_FOLDER}", "output", "-raw", "bucket_name"],
                     capture_output=True, text=True)
    except FileNotFoundError:
        raise BucketNotFound(f"Terraform isn't installed. {help_text}") from None
    name = (result.stdout or "").strip()
    if result.returncode != 0 or not name:
        raise BucketNotFound(help_text)
    return name


def s3_client():
    import boto3

    return boto3.client("s3", region_name=REGION)


def _time_from_name(path):
    try:
        return datetime.strptime(Path(path).stem, TIME_FORMAT)
    except ValueError:
        return None


def call_pictures_for(video_path, calls_folder=CALLS_FOLDER):
    """Call pictures taken while this recording was made, oldest first."""
    video_path = Path(video_path)
    start = _time_from_name(video_path)
    if start is None or not Path(calls_folder).is_dir():
        return []
    end = datetime.fromtimestamp(video_path.stat().st_mtime) + END_SLACK
    pictures = []
    for picture in sorted(Path(calls_folder).glob("*.jpg")):
        taken = _time_from_name(picture)
        if taken is not None and start <= taken <= end:
            pictures.append(picture)
    return pictures


def recording_uploads(video_path, calls_folder=CALLS_FOLDER):
    """[(local file, S3 key)] for a recording, its calibration and its call pictures."""
    video_path = Path(video_path)
    folder = f"recordings/{video_path.stem}/"
    uploads = [(video_path, folder + video_path.name)]
    calibration = Path(calibration_file_for(str(video_path)))
    if calibration.exists():
        uploads.append((calibration, folder + calibration.name))
    for picture in call_pictures_for(video_path, calls_folder):
        uploads.append((picture, f"{folder}calls/{picture.name}"))
    return uploads


def upload_recording(video_path, s3, bucket, calls_folder=CALLS_FOLDER):
    """Upload everything for one recording. Returns the S3 keys."""
    video_path = Path(video_path)
    if not video_path.exists():
        raise FileNotFoundError(f"No recording at {video_path}")
    uploads = recording_uploads(video_path, calls_folder)
    print(f"Uploading {len(uploads)} files to s3://{bucket}/recordings/{video_path.stem}/")
    for path, key in uploads:
        s3.upload_file(str(path), bucket, key)
        print(f"  {path}")
    print("Uploaded.")
    return [key for _, key in uploads]


def newest_recording_since(started, folder=RECORDINGS_FOLDER):
    """The newest .mp4 written at or after started (seconds since 1970), or None."""
    folder = Path(folder)
    if not folder.is_dir():
        return None
    recent = [path for path in folder.glob("*.mp4") if path.stat().st_mtime >= started]
    return max(recent, key=lambda path: path.stat().st_mtime, default=None)
