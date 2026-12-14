"""FinOps model-tier cost analyzer and Firestore cache-hit verifier."""

import os

from google import genai
import httpx

MODEL_RATE_CARD_USD_PER_1K: tuple[tuple[str, float], ...] = (
    ("gemini-2.5-flash", 0.0001),
    ("gemini-2.5-pro", 0.0025),
)


def benchmark_model_tiers(gcp_project: str, gcp_region: str) -> None:
    """Compare token footprint and illustrative spend between Flash and Pro tiers."""
    vertex_client = genai.Client(vertexai=True, project=gcp_project, location=gcp_region)
    sample_prompt = (
        'Classify this statement for trust-and-safety compliance: '
        '"This policy revision creates unnecessary friction for distributed teams."'
    )

    print("=== Vertex AI Model Tier Token Economics ===\n")
    for model_id, blended_rate in MODEL_RATE_CARD_USD_PER_1K:
        completion = vertex_client.models.generate_content(model=model_id, contents=sample_prompt)
        usage_stats = completion.usage_metadata
        combined_tokens = usage_stats.total_token_count
        projected_usd = (combined_tokens / 1000.0) * blended_rate
        print(f"Model: {model_id}")
        print(f"  Prompt tokens:     {usage_stats.prompt_token_count}")
        print(f"  Completion tokens: {usage_stats.candidates_token_count}")
        print(f"  Combined tokens:   {combined_tokens}")
        print(f"  Illustrative cost: ${projected_usd:.6f}\n")


def audit_cache_reduction(service_origin: str) -> None:
    """Measure live `/v1/telemetry/counters` delta across a batch containing repeated payloads."""
    base = service_origin.rstrip("/")
    initial_count = httpx.get(f"{base}/v1/telemetry/counters", timeout=10.0).json()["vertex_invocations"]

    evaluation_batch = (
        "Confirmed infrastructure readiness for release.",
        "Confirmed infrastructure readiness for release.",
        "Second distinct architectural review comment.",
        "Confirmed infrastructure readiness for release.",
        "Second distinct architectural review comment.",
        "Final unique compliance sample for cache verification.",
    )
    for item in evaluation_batch:
        httpx.post(f"{base}/v1/evaluate/text", json={"content": item}, timeout=30.0)

    final_count = httpx.get(f"{base}/v1/telemetry/counters", timeout=10.0).json()["vertex_invocations"]
    upstream_executed = final_count - initial_count
    calls_saved = len(evaluation_batch) - upstream_executed

    print("=== Distributed Verdict Cache Savings ===")
    print(f"Submitted evaluations : {len(evaluation_batch)}")
    print(f"Actual Vertex AI calls: {upstream_executed}")
    print(f"Calls deflected       : {calls_saved}")


if __name__ == "__main__":
    project_id = os.environ["GCP_PROJECT_ID"]
    region_name = os.environ.get("GCP_REGION", "us-central1")
    endpoint = os.environ.get("CLOUDRUN_SERVICE_ENDPOINT", "http://localhost:8080")
    benchmark_model_tiers(project_id, region_name)
    audit_cache_reduction(endpoint)
