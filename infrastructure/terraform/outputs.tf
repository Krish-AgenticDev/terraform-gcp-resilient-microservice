output "cloudrun_service_url" {
  description = "Live HTTPS endpoint provisioned for the Cloud Run classifier service."
  value       = google_cloud_run_v2_service.classifier_runtime.uri
}

output "api_gateway_hostname" {
  description = "Managed API Gateway edge hostname enforcing consumer quotas."
  value       = google_api_gateway_gateway.safety_edge_gateway.default_hostname
}

output "artifact_registry_url" {
  description = "Docker repository URI for pushed microservice container revisions."
  value       = "${var.gcp_region}-docker.pkg.dev/${var.gcp_project_id}/${google_artifact_registry_repository.container_store.repository_id}"
}

output "runtime_service_account_email" {
  description = "Least-privilege IAM identity bound to the microservice containers."
  value       = google_service_account.runtime_identity.email
}
