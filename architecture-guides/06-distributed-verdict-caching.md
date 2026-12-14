# 06 — Distributed Verdict Caching

[`FirestoreVerdictStore`](../services/safety_microservice/app/verdict_store.py) stores JSON classification verdicts keyed by SHA-256 digests with a configurable `VERDICT_CACHE_TTL_SEC` expiration (3600s default):

- **Privacy Preservation**: Raw uploaded image bytes are hashed in memory to look up cached decisions and immediately discarded—binary media uploads are never stored on disk or in Firestore.
- **Policy Isolation**: Including `governance_mode` inside both `compute_text_digest()` and `compute_media_digest()` eliminates cross-policy cache poisoning during canary experiments.
- **Lazy TTL Eviction**: Expired documents trigger cache misses and overwrite in place when the fresh classification succeeds.
