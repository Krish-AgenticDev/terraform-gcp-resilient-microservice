# Terraform & Cloud Run Operations Runbook

End-to-end provisioning, container build, canary traffic shifting, rollback, fault-injection verification, and teardown sequence.

---

## 1. Local Environment & Container Image Bootstrap

```bash
# Authenticate CLI & Application Default Credentials
gcloud auth login
gcloud auth application-default login

# Create Python environment for tooling probes
python -m venv .venv
source .venv/bin/activate
pip install -r tooling-deps.txt

# Set active GCP project
export GCP_PROJECT_ID="your-gcp-project-id"
export GCP_REGION="us-central1"
```

---

## 2. Declarative Provisioning with Terraform (`infrastructure/terraform/`)

```bash
cd infrastructure/terraform
terraform init

# Initial deployment referencing your pushed Artifact Registry image
terraform apply \
  -var="gcp_project_id=${GCP_PROJECT_ID}" \
  -var="gcp_region=${GCP_REGION}" \
  -var="container_image_uri=${GCP_REGION}-docker.pkg.dev/${GCP_PROJECT_ID}/sentinel-classifier-images/sentinel-classifier:latest"
```

Export provisioned URLs directly from Terraform state:

```bash
export CLOUDRUN_SERVICE_ENDPOINT=$(terraform output -raw cloudrun_service_url)
export GATEWAY_HOST=$(terraform output -raw api_gateway_hostname)
export APIGATEWAY_ENDPOINT="https://${GATEWAY_HOST}"
```

---

## 3. Cloud Build Pipeline Execution (`infrastructure/cicd/pipeline-deploy.yaml`)

Execute from the repository root so Cloud Build uploads the full context cleanly:

```bash
gcloud builds submit . \
  --config=infrastructure/cicd/pipeline-deploy.yaml \
  --project="${GCP_PROJECT_ID}" \
  --substitutions="_DEPLOY_REGION=${GCP_REGION},_RELEASE_TAG=v1.0.0"
```

---

## 4. Canary Release, Traffic Shifting, and Rollback Verification

```bash
# Deploy strict policy revision with zero live traffic and an addressable URL tag
gcloud run deploy sentinel-classifier \
  --image="${GCP_REGION}-docker.pkg.dev/${GCP_PROJECT_ID}/sentinel-classifier-images/sentinel-classifier:v1.0.0" \
  --region="${GCP_REGION}" \
  --no-traffic \
  --tag="strict-canary" \
  --revision-suffix="v2-strict" \
  --update-env-vars="GOVERNANCE_MODE=strict"

# Inspect revision traffic map
gcloud run revisions list --service=sentinel-classifier --region="${GCP_REGION}"

# Shift 100% of live traffic back to stable standard revision
gcloud run services update-traffic sentinel-classifier \
  --region="${GCP_REGION}" \
  --to-revisions="sentinel-classifier-v1=100"
```

---

## 5. Fault Injection & Tooling Probes

```bash
# 50-way concurrency scale test against Cloud Run
python tooling/concurrency_probe.py --endpoint="${CLOUDRUN_SERVICE_ENDPOINT}" --total-requests=50

# Quota enforcement probe against API Gateway
python tooling/concurrency_probe.py \
  --endpoint="${APIGATEWAY_ENDPOINT}" \
  --total-requests=15 \
  --consumer-key="${GATEWAY_CONSUMER_KEY}"

# Flash vs. Pro unit economics & Firestore cache reduction audit
python tooling/finops_profiler.py
```

---

## 6. Clean Teardown

```bash
cd infrastructure/terraform
terraform destroy \
  -var="gcp_project_id=${GCP_PROJECT_ID}" \
  -var="container_image_uri=${GCP_REGION}-docker.pkg.dev/${GCP_PROJECT_ID}/sentinel-classifier-images/sentinel-classifier:latest"
```
