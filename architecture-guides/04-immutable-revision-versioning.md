# 04 — Immutable Revision Versioning

Cloud Run generates an immutable revision for every configuration or container change. Deploying a candidate policy (`GOVERNANCE_MODE=strict`) with `--no-traffic --tag=strict-canary` produces a dedicated HTTPS preview URL without diverting production users.

- Quality engineers can validate candidate behavior deterministically via the tagged endpoint (`https://strict-canary---...run.app`) alongside the untouched stable revision (`v1`) in the same cluster.
