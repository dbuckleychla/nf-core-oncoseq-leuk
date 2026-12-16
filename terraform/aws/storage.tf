# Read-only lookup: storage is always supplied and managed by the bucket owner.
data "aws_s3_bucket" "existing" {
  bucket = var.bucket_name
}

locals {
  bucket_name     = data.aws_s3_bucket.existing.id
  bucket_arn      = data.aws_s3_bucket.existing.arn
  s3_prefix       = trimsuffix(var.s3_prefix, "/")
  work_prefix     = var.work_prefix == null ? "${local.s3_prefix}/work" : trimsuffix(var.work_prefix, "/")
  metadata_prefix = trimsuffix(var.metadata_prefix, "/")
  results_prefix  = var.results_prefix == null ? "${local.s3_prefix}/results" : trimsuffix(var.results_prefix, "/")
}
