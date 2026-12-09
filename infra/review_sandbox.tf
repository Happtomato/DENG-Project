# Reviewers can reproduce transformations without changing production data.
resource "google_bigquery_dataset" "review" {
  project                    = var.project_id
  dataset_id                 = "deng_review_hs26"
  location                   = "EU"
  description                = "Isolated HS26 pipeline reproduction; no production writes"
  delete_contents_on_destroy = false
  depends_on                 = [google_project_service.api]
}

resource "google_storage_bucket" "review" {
  project                     = var.project_id
  name                        = "${var.project_id}-deng-review"
  location                    = "EU"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = false
  depends_on                  = [google_project_service.api]
}

resource "google_bigquery_dataset_iam_member" "reviewer_sandbox" {
  project    = var.project_id
  dataset_id = google_bigquery_dataset.review.dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${google_service_account.reviewer.email}"
  condition {
    title      = "hs26_review_window"
    expression = "request.time < timestamp(\"${var.reviewer_access_until}\")"
  }
}

resource "google_storage_bucket_iam_member" "reviewer_sandbox" {
  bucket = google_storage_bucket.review.name
  role   = "roles/storage.objectUser"
  member = "serviceAccount:${google_service_account.reviewer.email}"
  condition {
    title      = "hs26_review_window"
    expression = "request.time < timestamp(\"${var.reviewer_access_until}\")"
  }
}

resource "google_storage_bucket_iam_member" "reviewer_metadata" {
  for_each = toset([google_storage_bucket.raw.name, google_storage_bucket.review.name])
  bucket   = each.value
  role     = "roles/storage.legacyBucketReader"
  member   = "serviceAccount:${google_service_account.reviewer.email}"
  condition {
    title      = "hs26_review_window"
    expression = "request.time < timestamp(\"${var.reviewer_access_until}\")"
  }
}
