# Terraform GCP Resilient Microservice

An infrastructure-as-code **Google Cloud Platform AI Microservice** (`sentinel-classifier`) provisioned end-to-end with **Terraform**, built into a non-root container via **Cloud Build**, governed at the perimeter by **Cloud API Gateway**, backed by **Firestore** policy-isolated caching, and hardened around **Vertex AI Gemini** for multimodal text and image compliance evaluation.

---

## Executive Overview

Production AI services rarely fail because the underlying foundation model cannot classify a clean sample; they fail at infrastructure and reliability boundaries: unthrottled concurrency spikes, hanging upstream HTTP sockets, cross-revision cache contamination during canary rollbacks, leaked container credentials, and runaway token spend.

**`terraform-gcp-resilient-microservice`** resolves each failure mode systematically as composable platform engineering layers:

- **Declarative GCP Provisioning (Terraform)**: Codifies required APIs, Artifact Registry repositories, least-privilege IAM service accounts, Firestore Native databases, Cloud Run v2 scaling ceilings, and OpenAPI-enforced API Gateway edges in reproducible `.tf` state.
- **Zero-Secret Container Security**: Drops root privileges inside the container (`nonroot_runner`), relies exclusively on workload IAM identities (`roles/aiplatform.user`, `roles/datastore.user`), enforces 5,000-character and 5 MB input bounds (`413`), and validates binary uploads (`JPEG`, `PNG`, `WebP`) strictly by leading magic-byte signatures (`415`).
- **Policy-Isolated Canary & Rollback Integrity**: Hashes `(modality, governance_mode, normalized_input)` inside SHA-256 Firestore cache keys so deploying a `strict` canary revision never contaminates `standard` responses after instant traffic rollback.
- **Layered Resilience & FinOps Telemetry**: Wraps Vertex AI invocations inside bounded millisecond deadlines (`INFERENCE_TIMEOUT_MS`), jittered exponential retries (`tenacity`), API Gateway per-project rate quotas (`429`), and live `/v1/telemetry/counters` invocation tracking.

---

## System Topology & Control Plane

```mermaid
flowchart LR
    Caller["Browser Console / API Consumers"] -->|"HTTPS + Consumer API Key"| Edge["Cloud API Gateway<br/>(OpenAPI 2.0 Quota: 10 req/min)"]
    Edge -->|"HTTP/2 Proxy"| Run["Cloud Run v2<br/>(sentinel-classifier, max_instances=10)"]

    subgraph Guardrails["Application Resilience Layer"]
        direction TB
        Ingress["Payload Ceiling & Magic-Byte Guard<br/>(HTTP 413 / 415)"]
        Cache["FirestoreVerdictStore<br/>(SHA-256 Scoped by governance_mode)"]
        Retry["VertexSafetyClassifier<br/>(10s Deadline + Tenacity Backoff)"]
    end

    Run --> Ingress --> Cache
    Cache -->|"Cache Miss"| Retry -->|"Workload IAM Auth"| Vertex["Vertex AI<br/>(gemini-2.5-flash)"]
    Cache -->|"Cache Hit (0 Tokens)"| Run

    Terraform["Terraform IaC<br/>(infrastructure/terraform/)"] -.->|"Provisions Stack & IAM"| Edge
    CloudBuild["Cloud Build GitOps<br/>(infrastructure/cicd/)"] -.->|"Builds & Rolls Out Container"| Run
```

---

## Request Lifecycle & Fault Handling

```mermaid
sequenceDiagram
    participant Client as Caller / Console
    participant GW as Cloud API Gateway
    participant API as Cloud Run (Flask + Gunicorn)
    participant Store as FirestoreVerdictStore
    participant Vertex as VertexSafetyClassifier

    Client->>GW: POST /v1/evaluate/text?key=...
    alt Consumer quota exceeded
        GW-->>Client: HTTP 429 Too Many Requests
    else Within quota
        GW->>API: Forward HTTP/2 JSON payload
        API->>Store: fetch_cached_verdict(sha256(mode + text))
        alt Cache Hit within TTL
            Store-->>API: Stored verdict JSON
            API-->>Client: HTTP 200 (served_from_cache=true)
        else Cache Miss
            API->>Vertex: classify_payload() (timeout=10s, max_attempts=3)
            alt Transient 429 / socket stall
                Vertex->>Vertex: Exponential backoff retry + Cloud Logging warning
            else Upstream safety intervention
                Vertex-->>API: Flagged upstream_safety_intervention schema
            else Persistent failure
                API-->>Client: HTTP 502 upstream_inference_unavailable
            end
            Vertex-->>Store: persist_verdict(digest, schema)
            API-->>Client: HTTP 200 (served_from_cache=false)
        end
    end
```

---

## Production Hardening Capabilities

| Engineering Dimension | Platform Mechanism | Verification Target |
| --- | --- | --- |
| **Declarative Infrastructure** | [main.tf](infrastructure/terraform/main.tf) provisions APIs, IAM, Artifact Registry, Firestore, Cloud Run v2, and API Gateway | `terraform plan && terraform apply` |
| **Autoscaling & Concurrency** | Gunicorn (`2` workers × `8` threads) capped at `max_instance_count = 10` | [concurrency_probe.py](tooling/concurrency_probe.py) (`--total-requests=50`) |
| **Deterministic Containers** | Multi-layer [Dockerfile](services/safety_microservice/Dockerfile) with `uv` binary + non-root runtime user | [pipeline-deploy.yaml](infrastructure/cicd/pipeline-deploy.yaml) |
| **Canary & Rollback Isolation** | `--no-traffic --tag` preview revisions paired with policy-scoped cache keys | [04-immutable-revision-versioning.md](architecture-guides/04-immutable-revision-versioning.md) |
| **Binary Upload Security** | [media_inspector.py](services/safety_microservice/app/media_inspector.py) checks raw file header bytes (`JPEG`, `PNG`, `WebP`) | Rejects spoofed `.jpg` uploads with `415` |
| **Deadline & Retry Budget** | `10_000 ms` Vertex timeout inside `3` backoff attempts inside `30s` Cloud Run limit | [vertex_classifier.py](services/safety_microservice/app/vertex_classifier.py) |
| **Edge Rate Quotas** | [gateway_contract.yaml](infrastructure/api_gateway/gateway_contract.yaml) limits projects to `10` text calls/min | [concurrency_probe.py](tooling/concurrency_probe.py) (`--consumer-key=...`) |
| **FinOps Token Economics** | Compares `gemini-2.5-flash` vs. `gemini-2.5-pro` spend and audits live cache deflection | [finops_profiler.py](tooling/finops_profiler.py) |

---

## Service API Surface

| Endpoint | Method | Purpose & Safeguards |
| --- | --- | --- |
| `/` | `GET` | Serves the browser testing interface ([console.html](services/safety_microservice/web/console.html)) |
| `/readiness` | `GET` | Returns readiness metadata (`service`, `active_policy`, `model`) unauthenticated |
| `/v1/evaluate/text` | `POST` | Evaluates JSON `{"content": "..."}` (`<= 5,000` chars); caches by SHA-256 (`standard` vs. `strict`) |
| `/v1/evaluate/media` | `POST` | Evaluates multipart form `media` upload (`<= 5 MB`); validates magic bytes and extracts OCR text |
| `/v1/telemetry/counters` | `GET` | Exposes cumulative live `vertex_invocations` counter to verify cache bypass vs. hit savings |

---

## Repository Blueprint

| Path | Responsibility |
| --- | --- |
| [`infrastructure/terraform/`](infrastructure/terraform/main.tf) | Complete GCP Terraform stack (`versions.tf`, `variables.tf`, `main.tf`, `outputs.tf`) |
| [`infrastructure/api_gateway/gateway_contract.yaml`](infrastructure/api_gateway/gateway_contract.yaml) | OpenAPI 2.0 specification defining `safety-evaluation-units` quotas and backend routing |
| [`infrastructure/cicd/pipeline-deploy.yaml`](infrastructure/cicd/pipeline-deploy.yaml) | Cloud Build build-push-deploy pipeline preserving all explicit runtime environment flags |
| [`services/safety_microservice/app/http_server.py`](services/safety_microservice/app/http_server.py) | Flask route factory, payload bounds checking (`413`), and structured JSON error handling |
| [`services/safety_microservice/app/vertex_classifier.py`](services/safety_microservice/app/vertex_classifier.py) | Vertex AI Gemini wrapper enforcing HTTP deadlines, `tenacity` retries, and safety filter mapping |
| [`services/safety_microservice/app/verdict_store.py`](services/safety_microservice/app/verdict_store.py) | Policy-aware Firestore cache store with lazy TTL eviction |
| [`services/safety_microservice/app/policy_templates.py`](services/safety_microservice/app/policy_templates.py) | System prompt builder insulating classification instructions from adversarial user input |
| [`services/safety_microservice/app/verdict_models.py`](services/safety_microservice/app/verdict_models.py) | Strict Pydantic v2 response contracts (`TextAssessmentPayload`, `MediaAssessmentPayload`) |
| [`tooling/`](tooling/concurrency_probe.py) | Threaded concurrency stress-test utility (`concurrency_probe.py`) and token economics profiler (`finops_profiler.py`) |
| [`architecture-guides/`](architecture-guides/00-resilience-blueprint.md) | 11 structured platform engineering guides covering every production resilience pattern |
| [`OPERATIONS_RUNBOOK.md`](OPERATIONS_RUNBOOK.md) | Command-by-command setup, Terraform apply, canary shifting, fault injection, and teardown guide |

---

## Deployment & Verification Quickstart

```bash
# 1. Authenticate Google Cloud SDK and initialize local Python tooling environment
gcloud auth application-default login
python -m venv .venv && source .venv/bin/activate
pip install -r tooling-deps.txt

# 2. Provision cloud infrastructure declaratively via Terraform
cd infrastructure/terraform
terraform init
terraform apply \
  -var="gcp_project_id=YOUR_GCP_PROJECT_ID" \
  -var="container_image_uri=us-central1-docker.pkg.dev/YOUR_GCP_PROJECT_ID/sentinel-classifier-images/sentinel-classifier:latest"

# 3. Export provisioned endpoints from Terraform outputs
export CLOUDRUN_SERVICE_ENDPOINT=$(terraform output -raw cloudrun_service_url)
export APIGATEWAY_ENDPOINT="https://$(terraform output -raw api_gateway_hostname)"
cd ../..

# 4. Stress-test autoscaling, verify gateway throttling (429), and audit FinOps savings
python tooling/concurrency_probe.py --endpoint="${CLOUDRUN_SERVICE_ENDPOINT}" --total-requests=50
python tooling/concurrency_probe.py --endpoint="${APIGATEWAY_ENDPOINT}" --total-requests=15 --consumer-key="YOUR_KEY"
python tooling/finops_profiler.py
```

For full canary deployment (`--no-traffic --tag`), revision traffic rollbacks, and `terraform destroy` cleanup commands, see [OPERATIONS_RUNBOOK.md](OPERATIONS_RUNBOOK.md) and the curriculum starting at [architecture-guides/00-resilience-blueprint.md](architecture-guides/00-resilience-blueprint.md).
