"""Execute the CPU-only severity and full rules workflow regression oracle."""
import argparse
import json
import os
import statistics
import sys
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / "backend"))
os.environ.update(RESQAI_DEMO="1", RESQAI_SEQUENTIAL_DEMO="1", ENABLE_OPENAI="0")

from app.scoring import assess  # noqa: E402
from app.workflow import run_workflow  # noqa: E402


def read(name):
    return json.loads((ROOT / "generated" / name).read_text(encoding="utf-8"))


def check_workflow(actual, expected, location):
    report = actual["report"]
    assert [entry["node"] for entry in actual["logs"]] == expected["log_nodes"]
    assert report["provider"] == expected["provider"]
    for key in ("category", "score", "severity", "resources"):
        assert report[key] == expected[key], (key, report[key], expected[key])
        assert actual[key] == expected[key]
    assert [round(points * 4) for points in report["factors"].values()] == expected["quarter_points"]
    assert report["observation"] is None
    assert location in report["summary"] and f'{expected["score"]}/100' in report["summary"]
    assert len(report["plan"]) == 4 and report["plan"] == actual["plan"]
    assert report["plan"][0].startswith("Request immediate") == expected["immediate_review"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    failures = []
    elapsed = []
    severity = read("severity.json")
    for item in severity:
        result = assess(**item["input"])
        expected = item["expected"]
        if result[:2] != (expected["score"], expected["severity"]) or [
            round(points * 4) for points in result[2].values()
        ] != expected["quarter_points"]:
            failures.append({"id": item["id"], "expected": expected, "actual": result})
    incidents = {item["id"]: item for item in read("incidents.json")}
    workflow = read("multi-agent.json")
    for item in workflow:
        record = incidents[item["incident_ref"]]
        start = perf_counter()
        try:
            result = run_workflow({"incident": {**record["input"], "simulated": True}, "image": None})
            check_workflow(result, item["expected_rules"], record["input"]["location"])
        except (AssertionError, KeyError, TypeError) as exc:
            failures.append({"id": item["id"], "detail": str(exc)})
        elapsed.append((perf_counter() - start) * 1000)
    document = {
        "lane": "in-process sequential rules; no network, live AI or database",
        "case_counts": {"severity": len(severity), "workflows": len(workflow)},
        "failures": failures, "median_workflow_ms": round(statistics.median(elapsed), 3),
    }
    content = json.dumps(document, indent=2) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(content, encoding="utf-8")
    print(content, end="")
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
