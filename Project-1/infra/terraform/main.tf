terraform {
  required_version = ">= 1.6.0"
}

provider "aws" {
  region = "us-east-1"
}

resource "aws_s3_bucket" "fraud_artifacts" {
  bucket = "fraud-detection-artifacts-demo"
}

resource "aws_ecr_repository" "fraud_api" {
  name = "fraud-api"
}
