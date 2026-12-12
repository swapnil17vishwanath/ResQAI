# ResQAI architecture

```mermaid
flowchart LR
    Browser[Next.js console] -->|same-origin API and WebSocket| Gateway[Nginx]
    Gateway --> API[FastAPI]
    API --> DB[(PostgreSQL)]
    API <-->|transient change events| Redis[(Redis Pub/Sub)]
    API --> A[Incident analyzer]
    A -. optional text and photo .-> Model[OpenAI Responses API]
    A --> S[Severity estimator]
    S --> R[Resource allocator]
    R --> P[Action planner]
    P --> G[Report generator]
    G --> DB
    API --> Metrics[Prometheus and Grafana]
    API --> Traces[OpenTelemetry and Jaeger]
```

## Event flow

1. A signed-in citizen or staff member creates a report. Photos are uploaded individually, decoded, resized, and re-encoded to strip metadata. The incident is committed before the API publishes a notification.
2. An operator starts the analysis. The workflow classifies the incident, scores reported factors, proposes resource types, prepares verification steps, and saves an executive report with the stage timings.
3. An operator selects and confirms a specific team. The API claims an available team with a conditional database update and commits the assignment and response status in the same transaction. Resolving the incident releases its teams.
4. WebSocket events tell clients which kind of change occurred. React Query refetches authorized records, including on reconnect. Periodic polling covers gaps in Redis delivery. No incident payloads are broadcast.

## Severity formula

The score is the rounded sum of the following components.

| Reported input | Points |
| --- | --- |
| People affected | 0.25 per person, capped at 100 people |
| Injuries | 1.75 per injury, capped at 20 injuries |
| Location risk, 0–5 | 3 per level |
| Weather impact, 0–5 | 2 per level |
| Infrastructure damage, 0–5 | 3 per level |

The ranges are 0–25 Low, 26–50 Medium, 51–75 High, and 76–100 Critical. The weights are competition assumptions. The report records the factors and source so an operator can verify the assessment. Incident photos can provide contextual observations, but do not contribute to the score.

## Storage and access

Alembic creates users, incidents, incident images, severity assessments, resource assignments, response teams, agent logs, and audit logs. The migration includes foreign keys and indexes for report ownership, status, team availability, incident joins, and audit lookups. Demo bootstrap supplies fictional accounts, incidents, and teams. The SQL export can be regenerated with `alembic upgrade head --sql` against a PostgreSQL `DATABASE_URL`.

A signed JWT in an HttpOnly, same-origin session cookie identifies an account. Citizens can access their own reports. Medical staff can view the incident feed and teams. Operators can run assessments, update response status, and assign teams. Administrators manage accounts, register teams, and view audit entries. The login proxy rate-limits requests. The incident list shows the latest 250 accessible reports. Dashboard aggregates use this view.

The Leaflet map uses OpenStreetMap tiles, severity-colored markers, a heatmap, and the last positions entered for teams. A dashed line connects the chosen team and the incident. It represents a direct connection without road routing. The project does not ingest GPS telemetry from vehicles. Supply a tile provider suited to the deployment’s traffic and privacy needs. [OpenStreetMap tile usage policy](https://operations.osmfoundation.org/policies/tiles/).

## Deployment

Compose starts one migration job, PostgreSQL, Redis, FastAPI, Next.js, and the loopback Nginx gateway. Enable the `observe` profile for Prometheus, Grafana, and Jaeger. Set `OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger:4318` in the Compose environment to export traces. Grafana opens on port 3001 and uses the password from `.env`. Prometheus opens on port 9090 and Jaeger on port 16686. Logs record backend errors for the log collector in your environment.

The Azure workflow expects an existing resource group, two Container Apps, a migration job with the command `alembic upgrade head`, and an OIDC deployment identity. Configure the corresponding `AZURE_*` variables on the GitHub production environment and grant Azure access to the GHCR images. An HTTPS gateway must route `/api/*` to FastAPI with the prefix removed and route other paths to Next.js. Forward WebSocket upgrades, keep the metrics path private, set `API_ROOT_PATH=/api`, and point `PUBLIC_ORIGIN` at that public gateway. Configure managed PostgreSQL and Redis, deployment secrets, and secure cookies at the API. A single startup instance should provision the first admin before API replicas scale. Refresh the load-test, privacy, retention, and backup plan before using real incident data.
