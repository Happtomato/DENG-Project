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
  description = "Confirmed DENG cloud project; protects other projects in the same account."
  validation {
    condition     = var.project_id == "deng-pc-components"
    error_message = "This deployment is scoped to the confirmed deng-pc-components project."
  }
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

# The production dataset was initially created during the PostgreSQL cutover.
# Import its existing identity before the first plan that includes this resource.
resource "google_bigquery_dataset" "warehouse" {
  project                    = var.project_id
  dataset_id                 = var.warehouse_dataset
  location                   = "EU"
  delete_contents_on_destroy = false
  lifecycle {
    prevent_destroy = true
  }
}
