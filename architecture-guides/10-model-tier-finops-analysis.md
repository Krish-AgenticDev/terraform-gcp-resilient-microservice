# 10 — Model-Tier FinOps & Cost Optimization

[`tooling/finops_profiler.py`](../tooling/finops_profiler.py) measures real Vertex AI token consumption and cache effectiveness:

1. **Tier Selection (`benchmark_model_tiers`)**: Compares blended prompt + completion token spend across `gemini-2.5-flash` and `gemini-2.5-pro` for identical safety classification prompts.
2. **Cache Deflection Verification (`audit_cache_reduction`)**: Polls `/v1/telemetry/counters` before and after a 6-request burst containing duplicate payloads, proving empirically that `vertex_invocations` increments only on genuine cache misses.
