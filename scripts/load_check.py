"""
Small load check against a running backend (spec Phase 7: performance).

Not a benchmark: it shows whether the API stays correct and responsive with
a few concurrent users on one machine, and prints latency percentiles.

    python scripts/load_check.py [--base http://localhost:8000] [--users 4] [--requests 6]

Each simulated user registers (candidate), uploads sample_resume/sample.pdf
once, then sends `--requests` analyses (POST /analyze_resume) concurrently
with the other users. Per-user rate limits (30 analyses/minute) are not hit
with the defaults; sign-up is limited to 5 per minute per address, so
the default of 4 users (+1 warm-up) stays under it. Test accounts are
deleted at the end.
"""

import argparse
import statistics
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
HEADERS = {"X-Requested-With": "XMLHttpRequest"}
PASSWORD = "load check password 1"


def percentile(values, p):
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(round(p / 100 * (len(ordered) - 1))))]


def summary(name, latencies, errors):
    if not latencies:
        return f"{name:<16} no successful requests, errors={errors}"
    return (f"{name:<16} n={len(latencies):<3} errors={errors} "
            f"p50={statistics.median(latencies):.2f}s p95={percentile(latencies, 95):.2f}s max={max(latencies):.2f}s")


def run_user(base, n_requests, pdf):
    client = httpx.Client(base_url=base, headers=HEADERS, timeout=120)
    email = f"load-{uuid.uuid4().hex[:10]}@example.com"
    client.post("/auth/register", json={"email": email, "password": PASSWORD,
                                        "display_name": "Load Check", "role": "candidate"}).raise_for_status()
    started = time.perf_counter()
    upload = client.post("/resumes", files={"file": ("sample.pdf", pdf, "application/pdf")})
    upload_time = time.perf_counter() - started
    upload.raise_for_status()
    text = client.get(f"/resumes/{upload.json()['data']['id']}/versions/1").json()["data"]["extracted_text"]
    latencies, errors = [], 0
    for _ in range(n_requests):
        started = time.perf_counter()
        response = client.post("/analyze_resume", json={"resume_text": text})
        if response.status_code == 200 and response.json()["data"]["ats_score"] is not None:
            latencies.append(time.perf_counter() - started)
        else:
            errors += 1
    client.request("DELETE", "/auth/me", json={"password": PASSWORD})
    return upload_time, latencies, errors


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("--base", default="http://localhost:8000")
    parser.add_argument("--users", type=int, default=4)
    parser.add_argument("--requests", type=int, default=6)
    args = parser.parse_args()
    pdf = (ROOT / "sample_resume" / "sample.pdf").read_bytes()

    # Warm-up: the first analysis loads the embedding model
    run_user(args.base, 1, pdf)

    health = []
    with httpx.Client(base_url=args.base) as client:
        for _ in range(50):
            started = time.perf_counter()
            client.get("/health").raise_for_status()
            health.append(time.perf_counter() - started)

    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=args.users) as pool:
        results = list(pool.map(lambda _: run_user(args.base, args.requests, pdf), range(args.users)))
    wall = time.perf_counter() - started

    uploads = [r[0] for r in results]
    analyses = [t for r in results for t in r[1]]
    errors = sum(r[2] for r in results)
    print(f"{args.users} concurrent users x {args.requests} analyses, wall time {wall:.1f}s")
    print(summary("GET /health", health, 0))
    print(summary("POST /resumes", uploads, 0))
    print(summary("POST /analyze", analyses, errors))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
