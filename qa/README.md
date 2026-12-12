# ResQAI QA package

Start with the [strategy and release assessment](strategy.md) and [local execution results](results/summary.md). All fixture identities, incident text, and coordinates are synthetic. The attached brief ends mid-sentence in Section 14, so this package covers the end-to-end lifecycle implied by Sections 1–13.

| Brief sections | Source and artifacts |
| --- | --- |
| 1, 14 · Strategy and end-to-end | [Strategy, risks, release checks, and lifecycle coverage](strategy.md) |
| 2 · Functional cases | [540 execution cases](generated/functional.json) from [108 distinct behaviors](data/functional.spec) across five profiles |
| 3 · API | [Postman v2.1 collection](api/ResQAI.postman_collection.json), [API contract and verification](api/README.md) |
| 4 · AI | [500 scenarios, 100 per agent](generated/agent-scenarios.json), [evaluation method](ai/README.md), [deterministic runner](ai/evaluate.py) |
| 5 · Data | [1,000 incident reports](generated/incidents.json), [500 severity](generated/severity.json), [500 allocation](generated/allocations.json), [500 workflow](generated/multi-agent.json), [manifest](generated/manifest.json) |
| 6 · Security | [200 defensive control checks](generated/security-controls.json), [assessment and priorities](security.md) |
| 7 · Performance | [k6](performance/k6.js), [Locust](performance/locustfile.py), [strategy and report template](performance/README.md), [measured HTTP smoke](results/http-smoke.json) |
| 8 · Database | [PostgreSQL transaction and schema assertions](database/validate.sql), [database, backup, and restore plan](ops/README.md) |
| 9–11 · UI, WebSockets, GIS | [Playwright TypeScript](../frontend/tests/qa/console.spec.ts), [configuration](../frontend/playwright.qa.config.ts), [browser and map plan](browser.md) |
| 12 · Monitoring | [Prometheus alert fixtures](ops/prometheus.test.yml), [monitoring verification](ops/README.md) |
| 13 · Disaster recovery | [Fault drills with RPO/RTO tracking](ops/README.md) |

The cases are generated artifacts, and counts describe the catalog. Execution counts and unverified areas are recorded separately in the results. Regenerate the JSON with `python qa/generate.py` and the Postman collection with `python qa/api/build_collection.py` from the project root. The generators are deterministic and use only the Python standard library.

For integration runs, use an isolated ResQAI environment with synthetic accounts and data. Run the declared tools from the relevant working directory. Keep Newman raw output local because it can contain session cookies. The checked-in report uses summary counts.

## Reproduce the direct API checks

With Python dependencies installed, open a terminal in `backend` and start a new database file on a different port from the regular preview.

```powershell
$env:RESQAI_DEMO = '1'
$env:RESQAI_SEQUENTIAL_DEMO = '1'
$env:API_ROOT_PATH = '/api'
$env:DATABASE_URL = 'sqlite:///./qa-repro.sqlite3'
$env:PUBLIC_ORIGIN = 'http://127.0.0.1:8012'
python -m uvicorn app.main:app --host 127.0.0.1 --port 8012
```

From the project root, run the collection with Newman, supplying `admin_password` as a runner environment variable, and run `python qa/performance/smoke.py --out qa/results/http-smoke.json`. Use the Compose topology for gateway, PostgreSQL, Redis and LangGraph integration checks.
