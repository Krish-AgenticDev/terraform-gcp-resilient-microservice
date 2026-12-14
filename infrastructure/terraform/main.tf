locals {
  required_google_apis = toset([
    "run.googleapis.com",
    "cloudbuild.googleapis.com",
    "artifactregistry.googleapis.com",
    "aiplatform.googleapis.com",
    "firestore.googleapis.com",
    "apigateway.googleapis.com",
    "servicemanagement.googleapis.com",
    "servicecontrol.googleapis.com",
  ])
}

resource "google_project_service" "platform_apis" {
  for_each           = local.required_google_apis
  service            = each.key
  disable_on_destroy = false
}

resource "google_artifact_registry_repository" "container_store" {
  location      = var.gcp_region
  repository_id = "${var.service_identifier}-images"
  format        = "DOCKER"
  description   = "Immutable OCI container repository for ${var.service_identifier}."

  depends_on = [google_project_service.platform_apis]
}

resource "google_service_account" "runtime_identity" {
  account_id   = "${var.service_identifier}-runtime"
  display_name = "Sentinel Classifier Cloud Run Execution Identity"
}

resource "google_project_iam_member" "vertex_invoker" {
  project = var.gcp_project_id
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${google_service_account.runtime_identity.email}"
}

resource "google_project_iam_member" "firestore_accessor" {
  project = var.gcp_project_id
  role    = "roles/datastore.user"
  member  = "serviceAccount:${google_service_account.runtime_identity.email}"
}

resource "google_firestore_database" "verdict_cache_db" {
  name        = "(default)"
  location_id = var.gcp_region
  type        = "FIRESTORE_NATIVE"

  depends_on = [google_project_service.platform_apis]
}

resource "google_cloud_run_v2_service" "classifier_runtime" {
  name     = var.service_identifier
  location = var.gcp_region

  template {
    service_account = google_service_account.runtime_identity.email
    timeout         = "30s"

    scaling {
      min_instance_count = 0
      max_instance_count = var.max_cloudrun_instances
    }

    containers {
      image = var.container_image_uri

      ports {
        container_port = 8080
      }

      env {
        name  = "GCP_PROJECT_ID"
        value = var.gcp_project_id
      }
      env {
        name  = "GCP_REGION"
        value = var.gcp_region
      }
      env {
        name  = "GOVERNANCE_MODE"
        value = var.governance_mode
      }
      env {
        name  = "VERTEX_MODEL_ID"
        value = var.vertex_model_id
      }
      env {
        name  = "INFERENCE_TIMEOUT_MS"
        value = tostring(var.inference_timeout_ms)
      }
      env {
        name  = "VERDICT_CACHE_TTL_SEC"
        value = tostring(var.verdict_cache_ttl_sec)
      }
    }
  }

  depends_on = [
    google_project_service.platform_apis,
    google_firestore_database.verdict_cache_db,
  ]
}

resource "google_cloud_run_v2_service_iam_member" "public_gateway_invoker" {
  project  = google_cloud_run_v2_service.classifier_runtime.project
  location = google_cloud_run_v2_service.classifier_runtime.location
  name     = google_cloud_run_v2_service.classifier_runtime.name
  role     = "roles/run.invoker"
  member   = "allUsers"
}

resource "google_api_gateway_api" "safety_edge_api" {
  provider = google-beta
  api_id   = "${var.service_identifier}-edge"

  depends_on = [google_project_service.platform_apis]
}

resource "google_api_gateway_api_config" "safety_edge_config" {
  provider      = google-beta
  api           = google_api_gateway_api.safety_edge_api.api_id
  api_config_id = "${var.service_identifier}-cfg-v1"

  openapi_documents {
    document {
      path = "gateway_contract.yaml"
      contents = base64encode(
        templatefile("${path.module}/../api_gateway/gateway_contract.yaml", {
          cloudrun_backend_url = google_cloud_run_v2_service.classifier_runtime.uri
        })
      )
    }
  }

  lifecycle {
    create_before_destroy = true
  }
}

resource "google_api_gateway_gateway" "safety_edge_gateway" {
  provider   = google-beta
  region     = var.gcp_region
  api_config = google_api_gateway_api_config.safety_edge_config.id
  gateway_id = "${var.service_identifier}-gw"
}
