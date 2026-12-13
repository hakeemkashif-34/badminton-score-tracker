"""Train the shuttle detector on a cloud GPU, with one command:

    python run_cloud_train.py [--epochs 100] [--imgsz 1280] [--batch 8]

Uploads dataset/ to S3, turns on the GPU machine with Terraform, trains
there, saves the new shuttle.pt to S3, then turns the machine off. The
machine also powers itself off when training ends, and after 2 hours
whatever happens. Then download the model with run_download_model.py.

Needs an AWS account that allows GPU machines (not the free plan), a
quota of at least 4 vCPUs for G instances in us-east-2, and
terraform -chdir=terraform apply run once. Uses your login from aws configure.
"""

import argparse
import sys
from datetime import datetime
from pathlib import Path

from badminton_tracker.cloud.storage import BucketNotFound, bucket_name, s3_client
from badminton_tracker.cloud.training import Terraform, train_in_cloud
from badminton_tracker.detector.detector import IMAGE_SIZE
from badminton_tracker.referee.file_names import TIME_FORMAT
from badminton_tracker.services.output import print_line_by_line

print_line_by_line()

DATASET_FOLDER = Path("dataset")


def main():
    parser = argparse.ArgumentParser(description="Train the shuttle detector on a cloud GPU")
    parser.add_argument("--epochs", type=int, default=100, help="passes over the data (default 100)")
    parser.add_argument("--imgsz", type=int, default=IMAGE_SIZE,
                        help=f"training image size in px (default {IMAGE_SIZE})")
    parser.add_argument("--batch", type=int, default=8,
                        help="images per step (default 8, fits the GPU's 16 GB)")
    args = parser.parse_args()

    try:
        bucket = bucket_name()
    except BucketNotFound as error:
        sys.exit(str(error))
    run_id = datetime.now().strftime(TIME_FORMAT)
    try:
        result = train_in_cloud(DATASET_FOLDER, s3_client(), Terraform(), bucket, run_id,
                                epochs=args.epochs, imgsz=args.imgsz, batch=args.batch)
    except (FileNotFoundError, RuntimeError) as error:
        sys.exit(str(error))
    sys.exit(0 if result == "done" else 1)


if __name__ == "__main__":
    main()
