variable "gcp_project_id" {
  description = "Google Cloud project identifier hosting the resilient safety microservice."
  type        = string
}

variable "gcp_region" {
  description = "Primary regional deployment zone for Cloud Run, Artifact Registry, and API Gateway."
  type        = string
  default     = "us-central1"
}

variable "service_identifier" {
  description = "Canonical resource name prefix for Cloud Run, IAM identities, and Artifact Registry."
  type        = string
  default     = "sentinel-classifier"
}

variable "container_image_uri" {
  description = "Immutable container digest or tag stored in Artifact Registry."
  type        = string
}

variable "governance_mode" {
  description = "Active compliance threshold ('standard' or 'strict')."
  type        = string
  default     = "standard"
}

variable "vertex_model_id" {
  description = "Vertex AI Gemini model identifier used for multimodal evaluations."
  type        = string
  default     = "gemini-2.5-flash"
}

variable "max_cloudrun_instances" {
  description = "Upper autoscaling ceiling to protect upstream concurrency quotas."
  type        = number
  default     = 10
}

variable "inference_timeout_ms" {
  description = "HTTP client deadline for individual Gemini API calls in milliseconds."
  type        = number
  default     = 10000
}

variable "verdict_cache_ttl_sec" {
  description = "Time-to-live for persisted Firestore verdict documents in seconds."
  type        = number
  default     = 3600
}
