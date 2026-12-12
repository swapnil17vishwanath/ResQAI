# Local QA execution report

Executed on December 12, 2026 in isolated Windows loopback environments. The existing user preview remained on its original port and database.

| Check | Result | Test environment |
| --- | --- | --- |
| Backend lint and pytest | 18 passed, 92.15% line coverage | Python 3.12, SQLite, sequential rules lane; includes rollback/retry, concurrent claim and slow subscriber |
| Frontend build and TypeScript | Passed | Standalone Next.js build pointed at a separate QA API |
| Desktop and mobile browser QA | 8 passed | Chrome desktop and mobile emulation; exercised keyboard, dark shell, GIS, geolocation and live reconnect |
| Existing browser and frontend unit tests | 3 browser and 2 unit tests passed | Separate QA preview and Jest |
| Postman collection | 37 requests, 107 assertions passed | Newman on direct loopback FastAPI with isolated demo database |
| Severity oracle | 500 passed | In-process reference comparison |
| Full workflow oracle | 500 passed | Sequential rules execution. Median fixture workflow time 0.020 ms; model and database I/O excluded |
| SQL schema and rollback | Passed | Exported migration and SQL assertions executed in PGlite PostgreSQL WASM 19.0; zero fixture users after rollback |
| API metrics and route inventory | Passed | Agent counter, latency histogram and HTTP counter scraped. Requested refresh, standalone severity and dashboard routes returned 404 |
| HTTP smoke | 30 of 30 successful, p95 38.491 ms, 324.15 requests/s | Three workers, Windows loopback, SQLite health endpoint; short run |
| k6 local 100-user tier | 2,943 HTTP requests with zero failures, p95 137.87 ms, p99 817.38 ms | Thirty-second ramp, five-second peak hold and twenty-second ramp-down. Windows loopback, direct FastAPI and SQLite |

See the [rules report](rules-baseline.json), [HTTP smoke](http-smoke.json) and [k6 results](k6-100-local.json) for measured values. The 540 functional cases, 500 agent scenarios and 200 security controls are catalogs. This run executed the automated evidence listed above.

## Remaining release validation

Run the full Docker/PostgreSQL 17/Redis/LangGraph topology, Nginx limits and TLS policy, Firefox and WebKit lanes, Prometheus alert fixtures and live Grafana/OTLP checks, production-representative load tiers, provider quality evaluation, cloud rollout and backup/restore exercises. The embedded SQL and local browser runs cover a subset of those environments.

Windows Application Control blocked the downloaded Prometheus CLI. The alert fixture parsed as YAML, and the API emitted the expected metric series. Prometheus evaluation and alert delivery remain unverified.

## Contract and rollout gaps

- Session refresh, standalone severity and dashboard API routes are absent. Report generation uses the implemented incident-scoped endpoint.
- The fallback classifier is English-keyword based. Landslide and building collapse are outside its taxonomy.
- The GIS map renders direct lines and last-entered team positions. Clustering, road-route calculation, and continuous GPS telemetry are unavailable.
- Redis notification delivery is transient. The client reconciles durable state by refetch. Repeat the gap and reconnect tests across release replicas.
- Signup relies on a claimed email address. Production identity policy and gateway protection need independent verification.

**Release decision:** development QA evidence is available. Production sign-off is pending the items above.
