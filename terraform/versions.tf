# The state file (terraform.tfstate) stays on this Mac, in this folder:
# Terraform keeps it locally because no remote state is set up. Git ignores it.
terraform {
  required_version = ">= 1.5"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

# Uses your login from aws configure. No keys are kept in this repo.
provider "aws" {
  region = var.region

  default_tags {
    tags = {
      Project = "badminton-score-tracker"
    }
  }
}
