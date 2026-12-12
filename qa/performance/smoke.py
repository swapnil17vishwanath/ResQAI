"""Measure a bounded HTTP smoke run against the disposable loopback QA instance."""
import argparse
import json
import math
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import median
from time import perf_counter
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import urlopen


def observe(url):
    start = perf_counter()
    try:
        with urlopen(url, timeout=2) as response:
            headers_ms = (perf_counter() - start) * 1000
            body = json.load(response)
            ok = response.status == 200 and body == {"status": "ok"}
    except (URLError, OSError, ValueError):
        headers_ms, ok = None, False
    return (perf_counter() - start) * 1000, headers_ms, ok


def percentile(values, fraction):
    return round(sorted(values)[math.ceil(len(values) * fraction) - 1], 3) if values else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8012/api/health")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    url = urlsplit(args.url)
    if url.scheme != "http" or url.hostname not in ("localhost", "127.0.0.1") or url.path != "/api/health":
        parser.error("Expected a loopback QA /api/health endpoint")
    start = perf_counter()
    with ThreadPoolExecutor(max_workers=3) as pool:
        samples = list(pool.map(observe, [args.url] * 30))
    wall = perf_counter() - start
    elapsed = [sample[0] for sample in samples]
    headers = [sample[1] for sample in samples if sample[1] is not None]
    good = sum(sample[2] for sample in samples)
    result = {
        "lane": "Windows loopback SQLite health-only smoke", "route": url.path, "workers": 3,
        "requests": len(samples), "successful": good, "success_pct": 100 * good / len(samples),
        "median_ms": round(median(elapsed), 3), "p95_ms": percentile(elapsed, 0.95),
        "p99_ms": percentile(elapsed, 0.99), "headers_p95_ms": percentile(headers, 0.95),
        "requests_per_second": round(len(samples) / wall, 2),
        "production_capacity_inferred": False,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return good != len(samples)


if __name__ == "__main__":
    raise SystemExit(main())
