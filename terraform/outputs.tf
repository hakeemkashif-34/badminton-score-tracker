output "bucket_name" {
  description = "The S3 bucket. The Python scripts read this."
  value       = aws_s3_bucket.data.bucket
}

output "gpu_instance_id" {
  description = "The GPU training machine, or none when it's off."
  value       = var.gpu_enabled ? aws_instance.gpu[0].id : "none"
}

output "matches_table" {
  description = "The DynamoDB table for the match history."
  value       = aws_dynamodb_table.matches.name
}
