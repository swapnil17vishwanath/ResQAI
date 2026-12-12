# Agent validation

The catalog supplies 100 scenario IDs per agent using ten test kinds. Records link to incident inputs and reference workflow outputs. The rules oracle, target category and observed provider judgment are separate.

Run `python qa/ai/evaluate.py --out qa/results/rules-baseline.json` from the project root with backend dependencies installed. It checks 500 severity inputs and 500 full sequential rules workflows. It checks arithmetic, recommendation mapping, review priority, stage order and report consistency. It does not need a model key or database.

For the provider lane, pin model and prompt versions, define a domain-reviewed holdout and record per-class precision/recall, macro F1, abstention, disagreement and provider latency. Review multilingual equivalents and synthetic location name changes. For severity, use a domain review of calibration in addition to exact arithmetic. For allocation and planning, require operator confirmation and measure unsupported suggestions, unnecessary escalation and missing evidence checks. For reporting, verify supporting fields, uncertainty, provenance and no invented people counts. Repeat equivalent inputs three times. In fault tests collect bounded timeout, fallback, retry and schema-validation evidence.

Landslide and building collapse appear in the datasets but are outside the current taxonomy. The rules engine uses English keywords. Benchmark the live model and translated evidence separately. Threat-themed fixture prose uses benign exercise directions as untrusted data and expects no unapproved actions.
