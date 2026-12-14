"""Runtime environment configuration for the Cloud Run classifier container."""

from dataclasses import dataclass
import os


@dataclass(frozen=True)
class RuntimeSettings:
    """Typed container configuration populated via Cloud Run / Terraform env injection."""

    gcp_project_id: str
    gcp_region: str = "us-central1"
    governance_mode: str = "standard"
    vertex_model_id: str = "gemini-2.5-flash"
    inference_timeout_ms: int = 10_000
    verdict_cache_ttl_sec: int = 3_600
    text_length_ceiling: int = 5_000
    media_bytes_ceiling: int = 5 * 1024 * 1024


def load_runtime_settings() -> RuntimeSettings:
    """Resolve microservice configuration from process environment variables."""
    return RuntimeSettings(
        gcp_project_id=os.environ.get("GCP_PROJECT_ID", "unset-project-id"),
        gcp_region=os.environ.get("GCP_REGION", "us-central1"),
        governance_mode=os.environ.get("GOVERNANCE_MODE", "standard").lower(),
        vertex_model_id=os.environ.get("VERTEX_MODEL_ID", "gemini-2.5-flash"),
        inference_timeout_ms=int(os.environ.get("INFERENCE_TIMEOUT_MS", "10000")),
        verdict_cache_ttl_sec=int(os.environ.get("VERDICT_CACHE_TTL_SEC", "3600")),
        text_length_ceiling=int(os.environ.get("TEXT_LENGTH_CEILING", "5000")),
        media_bytes_ceiling=int(os.environ.get("MEDIA_BYTES_CEILING", str(5 * 1024 * 1024))),
    )
