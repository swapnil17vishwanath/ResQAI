# QA strategy and release assessment

## Quality strategy

Prioritize correct role and ownership, atomic incident and resource changes, reviewable AI outputs, and an operator’s ability to recover current state after a component fails. Use synthetic data in development and staging. Operations and a domain reviewer approve the severity policy and what operators see before production use. Human approval remains required for an assignment.

## Architecture, pyramid, and shift left

| Layer | What it proves | Suggested cadence or target |
| --- | --- | --- |
| Static and contract | TypeScript and Ruff, migrations, OpenAPI route inventory, lockfiles, YAML and alert validation | On change |
| Unit and agent nodes | Exact scoring, schema bounds, invalid provider responses, category mapping and plans | On change. Most automated assertions belong here |
| Integration | FastAPI, roles, upload processing, audit, rollback, concurrent team assignment, events, PostgreSQL and Redis | On pull request. SQLite for a fast lane and PostgreSQL for transaction behavior |
| Browser | First-time registration through operator resolution; UI landmarks; GPS; degraded map; live synchronization | Chromium and mobile on pull request. Firefox and WebKit before release |
| System and operations | Container boot, trace propagation, alert timing, controlled capacity, failover, backups and restore | Before release and after infrastructure changes |

Define acceptance and boundary examples before implementing each feature. Attach frontend/API contracts and risk labels to the change. Preserve existing QA jobs and add slow staging jobs after synthetic data and representative infrastructure are available. Use cleanup by per-run namespace or disposable environment, record versions and configuration, and retain sanitized JUnit and performance summaries. Treat retries as diagnostic evidence and investigate flaky cases.

## Release readiness

- [ ] Contract owner agrees on refresh, severity and dashboard endpoint expectations.
- [ ] Required code, policy, integration and browser tests pass on the release commit.
- [ ] PostgreSQL migrations, Redis reconnect and container health verified against the release image.
- [ ] Authorization, session policy, supported dependencies and privacy controls reviewed.
- [ ] Real-provider benchmarks recorded and a domain reviewer signs off on language coverage and severity quality.
- [ ] Capacity targets met with production-equivalent service mix and observability.
- [ ] Backup restore and recovery drills meet agreed RPO and RTO; alert receipt is demonstrated.
- [ ] Rollback tested and operator handoff accepted.

## Risk assessment matrix

Probability and impact each use 1–5. Scores 16–25 are critical, 10–15 high, 5–9 medium and 1–4 low. These are planning estimates.

| Risk | P × I | Controls and evidence | Status |
| --- | --- | --- | --- |
| Wrong attention level during an emergency | 4 × 5 = 20 | Domain calibration, labeled multilingual/provider holdout, human review | Deterministic arithmetic verified; clinical/operational quality pending |
| Citizen accesses someone else’s report or photo | 3 × 5 = 15 | Ownership filtering and role regression; staging access review | Local route checks passed |
| Team assigned twice | 3 × 5 = 15 | Conditional claim, transaction check and parallel request regression | Validate on PostgreSQL as the release database |
| Loss of the incident queue during outage | 3 × 5 = 15 | Recovery objectives, verified backups, event reconciliation | Restore drill pending |
| Misleading map or stale team coordinates | 4 × 4 = 16 | Direct-line labeling, explicit last-known position, degraded tile checks | No road route, clustering or telemetry integration |
| Lost or stale WebSocket notification | 4 × 3 = 12 | Bounded queue, reconnect and HTTP reconciliation | Browser and component evidence; multi-replica Redis pending |
| Public signup abuse or unverified identity | 3 × 4 = 12 | Edge throttle, identity policy and monitoring | Registration uses asserted email and password; verification policy pending |
| Untested deployment or rollback | 3 × 5 = 15 | Container smoke, migration review and staging release rehearsal | Cloud and Compose lifecycle unverified here |

## End-to-end lanes

| Journey | Test and evidence |
| --- | --- |
| First visit → register → incident reported | Existing registration browser scenario; API lifecycle collection asserts citizen registration, login and ownership |
| Photo report → classification → severity → executive review | Existing API image test and isolated UI assessment scenario; deterministic datasets verify arithmetic and report consistency |
| Operator allocates → responding → resolved → release → audit | Postman lifecycle and browser workflow; concurrent API tests check a single active claim |
| Disconnect → incident changes → reconnect → dashboard state reconciled | Playwright reconnect and WebSocket component queue regression; repeat against two API replicas on Redis |
| Provider fails → fallback → retry → report | Workflow mock and API rollback/retry tests; provider integration lane remains pending |
| Database backup → incident state restored | Operations drill and PostgreSQL validation script; populate RPO/RTO evidence before approval |

**Readiness assessment:** local functional evidence is available. Production sign-off is pending representative load, live provider evaluation, Compose/PostgreSQL/Redis verification, cross-engine coverage, and a restore drill.
