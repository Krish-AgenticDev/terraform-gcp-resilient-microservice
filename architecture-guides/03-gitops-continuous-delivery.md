# 03 — GitOps Continuous Delivery

[`infrastructure/cicd/pipeline-deploy.yaml`](../infrastructure/cicd/pipeline-deploy.yaml) automates container construction, Artifact Registry publication, and Cloud Run deployment from repository root context.

- Because CI triggers check out the full repository to `/workspace`, the Docker build step sets `dir: services/safety_microservice` explicitly.
- All runtime environment variables (`GOVERNANCE_MODE`, `VERTEX_MODEL_ID`, `INFERENCE_TIMEOUT_MS`, `VERDICT_CACHE_TTL_SEC`) are re-asserted during every deployment so stale overrides from temporary canary tests never linger silently.
