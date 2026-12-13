variable "region" {
  description = "AWS region for everything. The free plan only allows us-east-2."
  type        = string
  default     = "us-east-2"
}

variable "alert_email" {
  description = "Who gets the budget alert email."
  type        = string
  default     = "hakeemkashif34@gmail.com"
}

# GPU training. Off by default: run_cloud_train.py turns it on for one
# training run, then off again.

variable "gpu_enabled" {
  description = "Create the GPU training machine. Off by default. Needs a paid plan."
  type        = bool
  default     = false
}

variable "gpu_instance_type" {
  description = "The cheapest machine that trains YOLO well: 1 NVIDIA T4 GPU with 16 GB, 4 vCPUs."
  type        = string
  default     = "g4dn.xlarge"
}

variable "gpu_ami_name" {
  description = "AWS Deep Learning AMI with the NVIDIA driver and PyTorch in /opt/pytorch. The newest match is used."
  type        = string
  default     = "Deep Learning OSS Nvidia Driver AMI GPU PyTorch * (Ubuntu 22.04) *"
}

variable "max_training_minutes" {
  description = "The machine powers itself off, and so is deleted, this many minutes after it starts, whatever happens."
  type        = number
  default     = 120
}

variable "training_run_id" {
  description = "The training run, set by run_cloud_train.py. Its dataset is at training/<run>/dataset.zip."
  type        = string
  default     = ""
}

variable "epochs" {
  description = "Passes over the data."
  type        = number
  default     = 100
}

variable "imgsz" {
  description = "Training image size in px."
  type        = number
  default     = 1280
}

variable "batch" {
  description = "Images per step."
  type        = number
  default     = 8
}
