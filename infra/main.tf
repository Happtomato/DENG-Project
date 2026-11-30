terraform {
  required_version = ">= 1.5, < 2.0"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 7.0"
    }
  }
}

variable "project_id" {
  type        = string
  description = "Existing Google Cloud project with billing enabled."
}

variable "raw_bucket" {
  type        = string
  description = "Globally unique name for the private raw bucket."
}

variable "dataset_id" {
  type    = string
  default = "deng_prices"
}

provider "google" {
  project = var.project_id
}

data "google_project" "target" {
  project_id = var.project_id
}

resource "google_project_service" "api" {
  for_each           = toset(["storage.googleapis.com", "bigquery.googleapis.com"])
  service            = each.value
  disable_on_destroy = false
}

resource "google_storage_bucket" "raw" {
  project                     = var.project_id
  name                        = var.raw_bucket
  location                    = "EU"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  depends_on                  = [google_project_service.api]
}

resource "google_bigquery_dataset" "curated" {
  dataset_id  = var.dataset_id
  location    = "EU"
  description = "Curated hardware price observations"
  depends_on  = [google_project_service.api]
}

output "pipeline_config" {
  value = {
    project        = var.project_id
    project_number = data.google_project.target.number
    bucket         = google_storage_bucket.raw.name
    dataset        = google_bigquery_dataset.curated.dataset_id
  }
}
