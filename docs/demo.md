# ResQAI competition demo

## Four-minute presentation

| Time | Show | Explain |
| --- | --- | --- |
| 0:00–0:35 | Open Overview and the incident map | Reports and team availability are visible in a shared console. |
| 0:35–1:25 | Run the flood or earthquake simulator | A fictional report walks through classification, severity, resource recommendation, planning, and reporting. |
| 1:25–2:15 | Review the incident and its score | Expand the assessment and point to the reported factors and stage timings. |
| 2:15–3:05 | Assign an available team and resolve the incident | The operator makes the confirmation. The roster, incident state, and audit trail reflect the result. |
| 3:05–4:00 | Show architecture, source, and test results | Connect the UI behavior to persisted state, change events, and reproducible tests. |

For a repeatable profile, set the scenario count to 10. Record actual response times during the demo if asked about performance. The simulator allows small synthetic batches. It does not establish a production load limit.

## Architecture slide

Use the event flow in [architecture.md](architecture.md). Highlight the three decisions visible in the UI. The system assigns a priority, recommends resource types, and lets a human confirm a named team. Show PostgreSQL as the source of record and Redis as the live update transport.

## Judge questions

**How do you prevent double assignment?** The API conditionally changes an available team to Assigned inside the same transaction as the incident assignment record.

**What happens when the model is unavailable?** The analysis classifies with text rules and reports the provider used. The severity formula and workflow still run.

**How are you measuring model quality?** The demo uses synthetic cases, validates the structured output shape, and exposes the reasoning inputs and model source. A labeled local incident dataset is needed to assess classification accuracy and calibrate severity weights.

**Where did Codex contribute?** The development session used the prompt pack to translate the brief into source, migrations, infrastructure, and tests. Present the checked-in code and actual test output as evidence. Keep development tooling distinct from the optional model feature in the running app.

## Rubric evidence

| Category | Evidence to show |
| --- | --- |
| Lifecycle coverage and depth · 30 | Report, analysis, assignment, release, audit, and monitoring path |
| Codex capability use and fit · 25 | Implementation decisions, source changes, and verification logs |
| Model and reasoning discipline · 20 | Structured model output, deterministic scoring, fallback, and human confirmation |
| Working result and engineering craft · 15 | Running browser workflow, migration, API integration tests, and Compose configuration |
| Problem and originality · 10 | Coordination workflow and synthetic incident exercise |
