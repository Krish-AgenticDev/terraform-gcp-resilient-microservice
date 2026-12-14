# 07 — Exponential Retry Resilience

Transient Vertex AI rate-limiting (`429`) or brief network disruptions are absorbed inside [`VertexSafetyClassifier.classify_payload()`](../services/safety_microservice/app/vertex_classifier.py) using `tenacity`:

- `@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8), before_sleep=before_sleep_log(telemetry_logger, logging.WARNING), reraise=True)`
- Every backoff sleep emits a structured warning record visible inside Cloud Logging so SRE teams can distinguish transient upstream instability from application defects.
- Deliberate platform safety filter interventions (`SAFETY`, `PROHIBITED_CONTENT`, `IMAGE_SAFETY`) are mapped immediately to structured violations rather than retried uselessly.
