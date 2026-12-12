# Database, monitoring and recovery exercises

## Database and backups

Run `psql -X -v ON_ERROR_STOP=1 -f qa/database/validate.sql` against a fresh migrated QA PostgreSQL instance. It checks tables, indexes, synthetic CRUD, constraints, rollback and cascades. Fixture writes are rolled back; identity sequences can advance. Point `TEST_DATABASE_URL` in backend pytest at disposable PostgreSQL to execute migrations, drift check, rollback/retry and concurrent claims. For deadlock handling capture lock diagnostics in a controlled two-session drill and confirm both durable record and audit consistency after recovery.

Take an encrypted PostgreSQL dump of synthetic staging. Restore into a separate database and run Alembic check and SQL assertions. Compare counts, record IDs, image digests, scores, audit IDs and active assignments. Record commit cutoff and first usable read. Do not restore over the original database.

## Observability

From `qa/ops` run `promtool check rules ../../infra/alerts.yml` and `promtool test rules prometheus.test.yml`. In the monitoring profile verify internal scraping and public proxy policy. Create a test analysis, compare latency and outcome metric increments, and open the configured Grafana panels. Trigger and clear alert conditions on a disposable fixture. Verify downstream notification separately. With OTLP enabled inspect trace/service identity, log correlation and redaction of private content.

## Disaster recovery drills

Objectives are proposed starting points for review. Measure RPO from committed snapshot cutoff and RTO to the first successful operator journey.

| Component | Controlled trigger | Verify after recovery | Proposed RPO / RTO |
| --- | --- | --- | --- |
| PostgreSQL | Pause isolated database or detach its test network | Reconcile committed incidents, assignments, and audit | 5 min / 15 min |
| Redis | Stop Redis in a two-replica sandbox | HTTP convergence despite missed events, then live updates resume | 0 durable data / 2 min |
| API | Replace disposable backend process | Health, sessions, persisted reports and assignments | 0 durable data / 2 min |
| AI provider | Use timeout and invalid-schema stubs | Bounded fallback, source labeling and successful retry | 0 reported data / 1 min |
| Client network | Disconnect browser mid-update | Reconnect, compare stored state and reconcile uncertain writes | 0 committed data / 2 min |
| Storage | Use a read-only dry-run fixture and restore a snapshot separately | Schema, photos, audit and resumed writes | 5 min / 30 min |

Record timestamp, failure detection, first recovered read/write, committed loss, observed RPO/RTO and follow-up owner. These drills remain pending unless listed as executed in the local results.
