# 09 — Managed API Gateway Quota Enforcement

Rather than writing custom Redis token-bucket middleware inside Python routes, [`infrastructure/api_gateway/gateway_contract.yaml`](../infrastructure/api_gateway/gateway_contract.yaml) leverages GCP Cloud API Gateway's native quota engine provisioned by Terraform:

- Defines `safety-evaluation-units` metric and caps `safety-eval-per-minute` at `10` requests per minute per consumer project (`unit: "1/min/{project}"`).
- Requires `consumer_api_key` on `POST /v1/evaluate/text` while leaving `GET /readiness` unauthenticated for probe checks.
- Verify enforcement using `python tooling/concurrency_probe.py --endpoint="https://<gateway-host>" --total-requests=15 --consumer-key="<key>"`.
