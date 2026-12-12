# ResQAI

ResQAI is a competition project for disaster response coordination. Citizens submit incident reports with text, photos, and coordinates. Operators review severity and resource recommendations, confirm team assignments, and track resolution. The simulator seeds fictional incidents and teams around Pune.

## Run the demo

From this directory, with Docker and Docker Compose available:

```powershell
Copy-Item .env.example .env
docker compose up --build -d --wait
```

Open [the console](http://localhost:8080) and sign in with **operator@resqai.local** and **ResQAI-demo-2026**. The demo account has administrator privileges. The seeded environment uses PostgreSQL, Redis, and the five-stage LangGraph workflow. Use **Run simulation** to add flood, fire, or earthquake reports without an external AI key.

On **Incidents** and **Live map**, choose **Flood**, **Fire**, or **Earthquake** under **Incident type**. Staff can use **Incident source** to show submitted reports, simulations, or both without changing the selected type. The map markers and heatmap follow those filters. Administration keeps its separate **Simulation type** control.

The [Local hazard monitor](docs/hazard-monitor.md) automatically posts public forecast and observation signals to the dashboard for the configured area. The demo configuration defaults to Pune.

Select an incident type on the report form to make the report available under that filter immediately. If a report has no selected type, the filter uses its assessment category when available.

First-time visitors can choose **Create account** on the sign-in page. Enter an email and a password of at least 12 characters to create a citizen account and sign in. Citizens can submit and track their own reports. Administrators create staff accounts under **Administration → Create account**.

[FastAPI documentation](http://localhost:8080/api/docs) is available through the reverse proxy. Use `docker compose down` to stop the stack and retain the database.

### Run without Docker

Install Python 3.12 and Node.js 24. Run these in separate terminals. The backend uses SQLite and in-process WebSocket delivery in this mode.

```powershell
cd backend
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r production.lock
$env:RESQAI_DEMO = '1'
$env:PUBLIC_ORIGIN = 'http://localhost:3000'
.venv/Scripts/python.exe -m uvicorn app.main:app --port 8000
```

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Open [the local console](http://localhost:3000). Set `RESQAI_SEQUENTIAL_DEMO=1` in the backend terminal if your Windows host blocks LangGraph’s native dependency. This optional mode runs the same five steps sequentially and is available only with demo mode enabled.

### OpenAI image assessment

Set `RESQAI_DEMO=0`, `ENABLE_OPENAI=1`, `OPENAI_API_KEY`, and optionally `OPENAI_MODEL`. Set a fresh JWT secret and a bootstrap admin email and password. Run the database migration before starting the API. OpenAI handles non-synthetic classification and photo observations through the Responses API. The API keeps reported injury counts separate from model observations and falls back to text rules when the model is unavailable. Configure data handling and consent for your environment before enabling photo submissions to the provider. [OpenAI Responses API documentation](https://developers.openai.com/api/reference/responses/overview).

### Verification

```powershell
# From backend, after installing requirements.lock into your Python environment
python -m ruff check app tests alembic
python -m pytest --cov=app --cov-report=term-missing

# From frontend
npm.cmd run lint
npm.cmd test -- --coverage
npm.cmd run build
npx playwright install chromium
npm.cmd run e2e
```

The browser tests expect a running demo stack. Set `TEST_BASE_URL` to override port 8080. CI runs API integration tests against PostgreSQL and browser tests against the Compose stack. The competition brief sets a 90% coverage target. Unit coverage of the frontend formatting helpers does not measure React component coverage.

## Source and deployment

- `frontend/` contains the Next.js 15 app, TypeScript console, Tailwind, a shadcn/ui button primitive, React Query, and a Leaflet map.
- `backend/` contains the FastAPI API, SQLAlchemy models, Alembic migration, multi-agent workflow, and tests.
- `infra/` contains the PostgreSQL schema export, Nginx, Prometheus alerts, and Grafana provisioning.
- `.github/workflows/` contains CI and a manually triggered Azure Container Apps deployment workflow. Put this ResQAI folder at the root of its own repository to enable the workflows.

[Operating procedure](docs/ResQAI_SOP.docx) · [Architecture and deployment](docs/architecture.md) · [Competition demo](docs/demo.md) · [QA package and results](qa/README.md)
