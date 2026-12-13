"""Download a model trained on the cloud GPU into models/:

    python run_download_model.py             the newest one
    python run_download_model.py --run 2026-12-13_18-05-09

Saves it as models/shuttle-<run>.pt and never replaces models/shuttle.pt.
To use it, keep a copy of models/shuttle.pt, then copy the new one over it yourself.
"""

import argparse
import sys

from badminton_tracker.cloud.storage import BucketNotFound, bucket_name, s3_client
from badminton_tracker.cloud.training import download_model


def main():
    parser = argparse.ArgumentParser(description="Download a cloud-trained model from S3")
    parser.add_argument("--run", help="the training run (default: the newest)")
    args = parser.parse_args()
    try:
        path = download_model(s3_client(), bucket_name(), run_id=args.run)
    except (BucketNotFound, FileNotFoundError) as error:
        sys.exit(str(error))
    print(f"Saved {path}. models/shuttle.pt is unchanged.")


if __name__ == "__main__":
    main()
