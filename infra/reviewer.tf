variable "reviewer_access_until" {
  type        = string
  default     = "2026-12-31T23:00:00Z"
  description = "Reviewer access ends at midnight Europe/Zurich after the final peer-review deadline."
}

resource "google_service_account" "reviewer" {
  project      = var.project_id
  account_id   = "deng-reviewer-hs26"
  display_name = "DENG temporary read-only reviewer frontend"
  depends_on   = [google_project_service.runner_api]
}

resource "google_project_iam_member" "reviewer_query" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${google_service_account.reviewer.email}"
  condition {
    title      = "hs26_review_window"
    expression = "request.time < timestamp(\"${var.reviewer_access_until}\")"
  }
}

resource "google_project_iam_member" "reviewer_service_usage" {
  project = var.project_id
  role    = "roles/serviceusage.serviceUsageConsumer"
  member  = "serviceAccount:${google_service_account.reviewer.email}"
  condition {
    title      = "hs26_review_window"
    expression = "request.time < timestamp(\"${var.reviewer_access_until}\")"
  }
}

resource "google_bigquery_dataset_iam_member" "reviewer_data" {
  project    = var.project_id
  dataset_id = var.warehouse_dataset
  role       = "roles/bigquery.dataViewer"
  member     = "serviceAccount:${google_service_account.reviewer.email}"
  condition {
    title      = "hs26_review_window"
    expression = "request.time < timestamp(\"${var.reviewer_access_until}\")"
  }
}

resource "google_storage_bucket_iam_member" "reviewer_archive" {
  bucket = google_storage_bucket.raw.name
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:${google_service_account.reviewer.email}"
  condition {
    title      = "hs26_review_window"
    expression = "request.time < timestamp(\"${var.reviewer_access_until}\")"
  }
}

resource "google_project_iam_member" "reviewer_status" {
  for_each = toset(["roles/run.viewer", "roles/cloudscheduler.viewer"])
  project  = var.project_id
  role     = each.value
  member   = "serviceAccount:${google_service_account.reviewer.email}"
  condition {
    title      = "hs26_review_window"
    expression = "request.time < timestamp(\"${var.reviewer_access_until}\")"
  }
}

output "reviewer_service_account" {
  value = google_service_account.reviewer.email
}
