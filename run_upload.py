"""Upload a recording, its calibration file and its call pictures to S3:

    python run_upload.py recordings/2026-12-13_18-05-09.mp4
    python run_upload.py --latest

Uses the bucket Terraform made (terraform/) and your AWS login from
aws configure. python run_game.py --upload does this by itself after a
live game.
"""

import argparse
import sys
from pathlib import Path

from badminton_tracker.cloud.storage import BucketNotFound, bucket_name, newest_recording_since, s3_client, \
    upload_recording


def main():
    parser = argparse.ArgumentParser(description="Upload a recording to S3")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("video", nargs="?", help="the recording, e.g. recordings/2026-12-13_18-05-09.mp4")
    group.add_argument("--latest", action="store_true", help="the newest recording in recordings/")
    args = parser.parse_args()

    video = newest_recording_since(0) if args.latest else Path(args.video)
    if video is None:
        sys.exit("No recordings in recordings/.")
    try:
        upload_recording(video, s3_client(), bucket_name())
    except (BucketNotFound, FileNotFoundError) as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
