# 08 — Deadline & Timeout Budgets

Timeout configuration is layered deliberately so retries finish inside the HTTP container deadline without hanging worker threads:

| Layer | Budget | Purpose |
| --- | --- | --- |
| **Vertex AI SDK Client** | `10_000` ms (`INFERENCE_TIMEOUT_MS`) | Aborts stalled model generation calls cleanly |
| **Tenacity Retry Envelope** | Max 3 attempts + backoff | Keeps aggregate retry cycle under ~25s |
| **Gunicorn & Cloud Run v2** | `30s` request ceiling | Enforces hard container termination boundary and triggers JSON `502` fallback |
