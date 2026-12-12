# Capacity and performance plan

Use a dedicated, synthetic release-equivalent PostgreSQL/Redis stack. The k6 and Locust scripts use a single fixture login and approximately 65% incident reads, 25% roster reads and 10% health checks. They allow loopback targets only and require explicit opt-in above 100 users. Exercise analysis, writes and session creation as separate workloads.

| Users | Objective | Capture |
| ---: | --- | --- |
| 100 | Warm baseline | Request mix, success rate and full metric availability |
| 500 | Expected traffic | Throughput, latency, CPU/RAM and database pool |
| 1,000 | Peak traffic | Saturation and slow endpoints during steady hold |
| 5,000 | Capacity search | Stop after breach of approved failure or saturation limit |
| 10,000 | Platform ceiling | Run only with provisioned staging and generator capacity |

Warm up, hold for a representative period, ramp down, and repeat three times per tier. Suggested provisional steady-phase targets are p95 below 500 ms, p99 below 1 s and fewer than 1% failed requests. A one-user tier checks harness wiring. Set `QA_PASSWORD`, `QA_VUS`, and for elevated tiers `QA_CAPACITY_RUN=1`. Run `k6 run --summary-export=read-tier.json qa/performance/k6.js` or `locust -f qa/performance/locustfile.py --headless --host http://127.0.0.1:8012/api --csv read-tier`. [k6 scenarios](https://grafana.com/docs/k6/latest/using-k6/scenarios/).

## Result template

Record release, topology, dataset size, generator CPU/RAM and duration. For each tier record achieved concurrency, successful and failed requests, p50/p95/p99 response time, time to first byte, throughput, API CPU/RSS, PostgreSQL connections/locks, and Redis connections/memory. For a separate model workload record provider and fallback latency, failures, cost and quality.

The [health smoke](../results/http-smoke.json) contains 30 SQLite health requests across three workers. The [short k6 run](../results/k6-100-local.json) reached 100 readers for five seconds and passed the local thresholds. Neither run measures production capacity, CPU/memory, Redis, PostgreSQL or LLM latency. Tiers from 500 to 10,000 users and a sustained 100-user run remain pending.
