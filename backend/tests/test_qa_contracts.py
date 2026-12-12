import asyncio
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from app import events, main
from app.db import AgentLog
from app.main import app

REPORT = {
    "title": "QA contract fire", "description": "Fire reported in the synthetic exercise hall.",
    "location": "QA sector", "latitude": 18.52, "longitude": 73.856,
}


def test_analysis_rolls_back_partial_work_and_succeeds_on_retry(admin_client, monkeypatch):
    client = admin_client
    record = client.post("/incident", json=REPORT).json()
    incident_id = record["id"]
    real_analysis = main.run_analysis

    def simulated_failure(db, incident):
        incident.score = 80
        db.add(AgentLog(incident_id=incident.id, node="qa-fixture", duration_ms=1, outcome="error"))
        db.flush()
        raise TimeoutError("synthetic workflow timeout")

    try:
        monkeypatch.setattr(main, "run_analysis", simulated_failure)
        response = client.post(f"/analyze/{incident_id}")
        assert response.status_code == 503
        assert "synthetic workflow timeout" not in response.text
        detail = client.get(f"/incident/{incident_id}").json()
        assert detail["score"] is None and detail["report"] is None and not detail["agents"]
        monkeypatch.setattr(main, "run_analysis", real_analysis)
        assert client.post(f"/analyze/{incident_id}").status_code == 200
        assert len(client.get(f"/incident/{incident_id}").json()["agents"]) == 5
    finally:
        assert client.delete(f"/incident/{incident_id}").status_code == 204


def test_parallel_assignment_claims_one_team_once(admin_client):
    first = admin_client.post("/incident", json=REPORT).json()["id"]
    second = admin_client.post("/incident", json=REPORT).json()["id"]
    team = next(item for item in admin_client.get("/resources").json() if item["status"] == "Available")
    cookies = dict(admin_client.cookies)

    def claim(incident_id):
        # The fixture owns the only lifespan and event loop; each client uses its own cookie jar.
        session = TestClient(app, cookies=cookies)
        try:
            return session.post(f"/allocate/{incident_id}", json={"team_id": team["id"]}).status_code
        finally:
            session.close()

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = sorted(pool.map(claim, (first, second)))
        assert statuses == [201, 409]
        assignments = [entry for incident_id in (first, second)
                       for entry in admin_client.get(f"/incident/{incident_id}").json()["assignments"]]
        assert len(assignments) == 1 and not assignments[0]["released"]
    finally:
        for incident_id in (first, second):
            assert admin_client.delete(f"/incident/{incident_id}").status_code == 204


def test_slow_subscriber_discards_oldest_and_keeps_later_order(monkeypatch):
    async def exercise():
        queue = asyncio.Queue(maxsize=16)
        monkeypatch.setattr(events, "subscribers", {queue})
        for number in range(25):
            events.broadcast({"type": "qa.change", "sequence": number})
        assert queue.qsize() == 16
        assert [queue.get_nowait()["sequence"] for _ in range(16)] == list(range(9, 25))

    asyncio.run(exercise())
