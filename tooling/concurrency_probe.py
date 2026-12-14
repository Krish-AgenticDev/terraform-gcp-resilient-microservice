"""Concurrent load generator for Cloud Run autoscaling and API Gateway quota validation."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
import os
import time

import httpx

BENCHMARK_CORPUS: tuple[str, ...] = (
    "Balanced analysis with clear empirical supporting benchmarks.",
    "I hold a strong reservations regarding this rollout schedule.",
    "Deployment stability remains unacceptable during peak hours.",
    "Could you walk through the Terraform state locking mechanics?",
    "Stop wasting everyone's time with useless broken releases.",
)


@dataclass(frozen=True)
class ProbeOutcome:
    """Single HTTP benchmark sample recording response code and latency."""

    sequence_id: int
    status_label: str
    duration_sec: float


def dispatch_probe(
    target_origin: str,
    sequence_id: int,
    consumer_key: str | None,
) -> ProbeOutcome:
    """Send one evaluation request to `/v1/evaluate/text` and capture status/latency."""
    sample_text = f"{BENCHMARK_CORPUS[sequence_id % len(BENCHMARK_CORPUS)]} [seq={sequence_id}]"
    query_params = {"key": consumer_key} if consumer_key else None
    t_begin = time.perf_counter()

    try:
        http_reply = httpx.post(
            f"{target_origin.rstrip('/')}/v1/evaluate/text",
            json={"content": sample_text},
            params=query_params,
            timeout=30.0,
        )
        duration = round(time.perf_counter() - t_begin, 2)
        return ProbeOutcome(
            sequence_id=sequence_id,
            status_label=str(http_reply.status_code),
            duration_sec=duration,
        )
    except httpx.HTTPError as err:
        duration = round(time.perf_counter() - t_begin, 2)
        return ProbeOutcome(sequence_id=sequence_id, status_label=f"ERR:{err}", duration_sec=duration)


def run_benchmark_suite() -> None:
    """Parse CLI arguments, execute parallel probes, and summarize HTTP 200 vs 429 distribution."""
    cli_parser = argparse.ArgumentParser(description="Execute concurrent HTTP probes against Cloud Run or API Gateway.")
    cli_parser.add_argument(
        "--endpoint",
        default=os.environ.get("CLOUDRUN_SERVICE_ENDPOINT", "http://localhost:8080"),
        help="Base service or API Gateway URL.",
    )
    cli_parser.add_argument("--total-requests", type=int, default=50, help="Total POST evaluations to fire.")
    cli_parser.add_argument("--concurrency", type=int, default=50, help="Worker thread pool width.")
    cli_parser.add_argument(
        "--consumer-key",
        default=os.environ.get("GATEWAY_CONSUMER_KEY"),
        help="Optional API Gateway consumer API key query token.",
    )
    opts = cli_parser.parse_args()

    print(f"Dispatching {opts.total_requests} parallel requests to {opts.endpoint} ...")
    outcomes: list[ProbeOutcome] = []
    wall_start = time.perf_counter()

    with ThreadPoolExecutor(max_workers=opts.concurrency) as pool:
        jobs = [
            pool.submit(dispatch_probe, opts.endpoint, idx, opts.consumer_key)
            for idx in range(opts.total_requests)
        ]
        for completed in as_completed(jobs):
            outcomes.append(completed.result())

    total_wall = round(time.perf_counter() - wall_start, 2)
    outcomes.sort(key=lambda item: item.sequence_id)

    for entry in outcomes:
        print(f"  seq={entry.sequence_id:>3}  status={entry.status_label}  latency={entry.duration_sec}s")

    succeeded = sum(1 for item in outcomes if item.status_label == "200")
    throttled = sum(1 for item in outcomes if item.status_label == "429")
    print(f"\nSummary: {succeeded}/{len(outcomes)} succeeded, {throttled} throttled (429), elapsed={total_wall}s")


if __name__ == "__main__":
    run_benchmark_suite()
