variable "cloud_schedule_paused" {
  type        = bool
  default     = false
  description = "Pause or enable the source-free cloud transformation schedule."
}

variable "runner_region" {
  type    = string
  default = "europe-west1"
}

variable "runner_image" {
  type        = string
  description = "Immutable image digest published to the DENG Artifact Registry."
  default     = "europe-west1-docker.pkg.dev/deng-pc-components/deng-pipeline/runner:bootstrap"
}

variable "warehouse_dataset" {
  type    = string
  default = "deng_snapshot_20261130_120000"
}

resource "google_project_service" "runner_api" {
  for_each           = toset(["run.googleapis.com", "cloudscheduler.googleapis.com", "artifactregistry.googleapis.com", "iam.googleapis.com"])
  project            = var.project_id
  service            = each.value
  disable_on_destroy = false
}

resource "google_artifact_registry_repository" "pipeline" {
  project       = var.project_id
  location      = var.runner_region
  repository_id = "deng-pipeline"
  format        = "DOCKER"
  depends_on    = [google_project_service.runner_api]
}

resource "google_service_account" "runner" {
  project      = var.project_id
  account_id   = "deng-mediamarkt-runner"
  display_name = "DENG daily MediaMarkt pipeline"
  depends_on   = [google_project_service.runner_api]
}

resource "google_service_account" "scheduler" {
  project      = var.project_id
  account_id   = "deng-scheduler"
  display_name = "DENG Cloud Scheduler invoker"
  depends_on   = [google_project_service.runner_api]
}

resource "google_project_iam_member" "runner_jobs" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${google_service_account.runner.email}"
}

resource "google_bigquery_dataset_iam_member" "runner_data" {
  project    = var.project_id
  dataset_id = var.warehouse_dataset
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${google_service_account.runner.email}"
}

resource "google_storage_bucket_iam_member" "runner_objects" {
  bucket = google_storage_bucket.raw.name
  role   = "roles/storage.objectUser"
  member = "serviceAccount:${google_service_account.runner.email}"
}

resource "google_storage_bucket_iam_member" "runner_metadata" {
  bucket = google_storage_bucket.raw.name
  role   = "roles/storage.legacyBucketReader"
  member = "serviceAccount:${google_service_account.runner.email}"
}

resource "google_cloud_run_v2_job" "mediamarkt" {
  project             = var.project_id
  name                = "deng-mediamarkt-daily"
  location            = var.runner_region
  deletion_protection = false
  template {
    task_count  = 1
    parallelism = 1
    template {
      service_account = google_service_account.runner.email
      timeout         = "1200s"
      max_retries     = 0
      containers {
        image   = var.runner_image
        command = ["python", "-m", "backend.cloud.daily"]
        args    = ["--process-only"]
        resources {
          limits = { cpu = "1", memory = "1Gi" }
        }
        env {
          name = "DENG_PIPELINE_CONFIG"
          value = jsonencode({
            project           = var.project_id
            project_number    = data.google_project.target.number
            bucket            = google_storage_bucket.raw.name
            dataset           = var.dataset_id
            warehouse_dataset = var.warehouse_dataset
          })
        }
        env {
          name  = "PREFECT_HOME"
          value = "/tmp/prefect"
        }
        env {
          name  = "PREFECT_SERVER_ANALYTICS_ENABLED"
          value = "false"
        }
        env {
          name  = "GOOGLE_CLOUD_PROJECT"
          value = var.project_id
        }
      }
    }
  }
  depends_on = [google_project_service.runner_api, google_project_iam_member.runner_jobs,
    google_bigquery_dataset_iam_member.runner_data, google_storage_bucket_iam_member.runner_objects,
  google_storage_bucket_iam_member.runner_metadata]
}

resource "google_cloud_run_v2_job_iam_member" "scheduler_invoker" {
  project  = var.project_id
  location = google_cloud_run_v2_job.mediamarkt.location
  name     = google_cloud_run_v2_job.mediamarkt.name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.scheduler.email}"
}

resource "google_cloud_scheduler_job" "daily" {
  project          = var.project_id
  region           = var.runner_region
  name             = "deng-mediamarkt-0300"
  schedule         = "10 17 * * *"
  paused           = var.cloud_schedule_paused
  time_zone        = "Europe/Zurich"
  attempt_deadline = "60s"
  retry_config {
    retry_count = 0
  }
  http_target {
    http_method = "POST"
    uri         = "https://run.googleapis.com/v2/projects/${var.project_id}/locations/${var.runner_region}/jobs/${google_cloud_run_v2_job.mediamarkt.name}:run"
    body        = base64encode("{}")
    headers     = { "Content-Type" = "application/json" }
    oauth_token {
      service_account_email = google_service_account.scheduler.email
    }
  }
  depends_on = [google_cloud_run_v2_job_iam_member.scheduler_invoker]
}
