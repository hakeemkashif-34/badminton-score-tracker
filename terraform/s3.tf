# One private, encrypted bucket for recordings, call pictures, training
# data and models. Works on the free plan.
#
#   recordings/<recording>/...   run_upload.py and run_game.py --upload
#   training/<run>/...           run_cloud_train.py
#   models/<run>/shuttle.pt      the GPU machine

data "aws_caller_identity" "current" {}

resource "aws_s3_bucket" "data" {
  # Bucket names are shared by every AWS account, so add the account number.
  bucket = "badminton-score-tracker-${data.aws_caller_identity.current.account_id}"
}

resource "aws_s3_bucket_public_access_block" "data" {
  bucket = aws_s3_bucket.data.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_ownership_controls" "data" {
  bucket = aws_s3_bucket.data.id

  rule {
    object_ownership = "BucketOwnerEnforced"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "data" {
  bucket = aws_s3_bucket.data.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

# Half-finished uploads (a dropped connection) are cleared after a week, so they don't cost anything.
resource "aws_s3_bucket_lifecycle_configuration" "data" {
  bucket = aws_s3_bucket.data.id

  rule {
    id     = "clear-unfinished-uploads"
    status = "Enabled"

    filter {}

    abort_incomplete_multipart_upload {
      days_after_initiation = 7
    }
  }
}
