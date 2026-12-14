# 01 — Autoscaling & Concurrency Management

Cloud Run scales stateless containers horizontally from zero to `max_instance_count` (configured as `10` in Terraform's `google_cloud_run_v2_service`) based on active concurrent HTTP requests.

- **Unbounded risk**: Allowing infinite container expansion during an unexpected flood can exhaust upstream Vertex AI RPM quotas and amplify cloud billing.
- **Controlled concurrency**: Pairing Gunicorn (`--workers 2 --threads 8`) with Terraform `max_instance_count = 10` bounds worst-case concurrent fan-out cleanly.
- **Verification**: Dispatch 50 parallel evaluations with [`tooling/concurrency_probe.py`](../tooling/concurrency_probe.py) and inspect Cloud Logging instance IDs to confirm horizontal scale-out without dropped connections.
