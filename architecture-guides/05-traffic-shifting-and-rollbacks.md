# 05 — Canary Traffic Shifting & Instant Rollbacks

If a promoted `strict` canary revision begins rejecting ordinary constructive feedback, rolling back requires zero container rebuilds:

- Traffic percentages point instantaneously back to the previous healthy revision via `gcloud run services update-traffic --to-revisions=...=100`.
- Because [`FirestoreVerdictStore`](../services/safety_microservice/app/verdict_store.py) embeds `governance_mode` directly inside every document hash (`text:strict:...` vs `text:standard:...`), verdicts cached under the faulty `strict` revision are automatically bypassed the moment traffic reverts to `standard`.
