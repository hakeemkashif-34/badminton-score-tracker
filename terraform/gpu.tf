# The GPU training machine. Nothing here exists unless gpu_enabled = true,
# which run_cloud_train.py sets for one run. So a plain terraform apply
# works on the free plan, which doesn't allow GPU machines.
#
# Three things stop a surprise bill:
# 1. The machine schedules its own power off 2 hours after it starts,
#    before doing anything else (train_on_gpu.sh.tftpl).
# 2. It also powers off as soon as training ends, however it ends.
# 3. Powering off deletes it, with its disk (shutdown behaviour terminate),
#    and run_cloud_train.py then runs terraform with gpu_enabled = false.

locals {
  gpu_count = var.gpu_enabled ? 1 : 0
}

data "aws_ami" "gpu" {
  count       = local.gpu_count
  owners      = ["amazon"]
  most_recent = true

  filter {
    name   = "name"
    values = [var.gpu_ami_name]
  }

  filter {
    name   = "architecture"
    values = ["x86_64"]
  }
}

data "aws_vpc" "default" {
  count   = local.gpu_count
  default = true
}

# No way in: no SSH, nothing listening. Out only, for S3 and pip.
resource "aws_security_group" "gpu" {
  count       = local.gpu_count
  name_prefix = "badminton-gpu-"
  description = "GPU training machine: outbound only"
  vpc_id      = data.aws_vpc.default[0].id

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

data "aws_iam_policy_document" "gpu_assume" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "gpu" {
  count              = local.gpu_count
  name_prefix        = "badminton-gpu-"
  assume_role_policy = data.aws_iam_policy_document.gpu_assume.json
}

# Read the training data, write the log and the model. Nothing else.
resource "aws_iam_role_policy" "gpu_s3" {
  count = local.gpu_count
  name  = "training-bucket"
  role  = aws_iam_role.gpu[0].id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["s3:GetObject"]
        Resource = ["${aws_s3_bucket.data.arn}/training/*"]
      },
      {
        Effect   = "Allow"
        Action   = ["s3:PutObject"]
        Resource = ["${aws_s3_bucket.data.arn}/training/*", "${aws_s3_bucket.data.arn}/models/*"]
      },
    ]
  })
}

resource "aws_iam_instance_profile" "gpu" {
  count       = local.gpu_count
  name_prefix = "badminton-gpu-"
  role        = aws_iam_role.gpu[0].name
}

resource "aws_instance" "gpu" {
  count                  = var.gpu_enabled ? 1 : 0
  ami                    = data.aws_ami.gpu[0].id
  instance_type          = var.gpu_instance_type
  vpc_security_group_ids = [aws_security_group.gpu[0].id]
  iam_instance_profile   = aws_iam_instance_profile.gpu[0].name

  # Powering off deletes the machine, so a stopped machine never sits there.
  instance_initiated_shutdown_behavior = "terminate"

  user_data = templatefile("${path.module}/train_on_gpu.sh.tftpl", {
    bucket        = aws_s3_bucket.data.bucket
    run_id        = var.training_run_id
    epochs        = var.epochs
    imgsz         = var.imgsz
    batch         = var.batch
    max_minutes   = var.max_training_minutes
    train_minutes = var.max_training_minutes - 15
  })
  user_data_replace_on_change = true

  metadata_options {
    http_endpoint = "enabled"
    http_tokens   = "required"
  }

  root_block_device {
    volume_type           = "gp3"
    volume_size           = 100
    encrypted             = true
    delete_on_termination = true
  }

  tags = {
    Name        = "badminton-gpu-training"
    TrainingRun = var.training_run_id
  }

  lifecycle {
    precondition {
      condition     = var.training_run_id != ""
      error_message = "Start training with python run_cloud_train.py, which sets training_run_id."
    }
  }
}
