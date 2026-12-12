from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image

from app.main import app

REPORT = {
    "title": "Warehouse fire", "description": "Smoke and fire seen at the warehouse.", "location": "Pune",
    "latitude": 18.52, "longitude": 73.856, "people": 100, "injuries": 20, "location_risk": 5,
    "weather": 5, "damage": 5,
}


def test_incident_lifecycle(admin_client):
    client = admin_client
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/config").json()["demo"]
    before = len(client.get("/incident").json())
    assert client.post("/incident", json={**REPORT, "latitude": 400}).status_code == 422
    with client.websocket_connect("/ws", headers={"Origin": "http://testserver"}) as socket:
        created = client.post("/incident", json=REPORT)
        assert created.status_code == 201
        assert socket.receive_json() == {"type": "incident.created"}
    incident = created.json()
    detail_path = "/incident/" + str(incident["id"])
    assert incident["severity"] == "Pending"
    assert len(client.get("/incident").json()) == before + 1
    assert client.post(f'/generate-report/{incident["id"]}').status_code == 409
    assert client.post(detail_path + "/images", files={"image": ("fake.png", b"bad")}).status_code == 422
    photo = BytesIO()
    Image.new("RGB", (10, 10), "white").save(photo, format="PNG")
    uploaded = client.post(detail_path + "/images", files={"image": ("report.png", photo.getvalue(), "image/png")})
    assert uploaded.status_code == 201
    fetched = client.get(detail_path + "/images/" + str(uploaded.json()["id"]))
    assert fetched.status_code == 200
    assert fetched.headers["Content-Type"] == "image/jpeg"
    assert client.get(detail_path + "/images/98765").status_code == 404
    analysis = client.post(f'/analyze/{incident["id"]}')
    assert analysis.status_code == 200
    assert analysis.json()["score"] == 100
    assert analysis.json()["category"] == "Fire"
    assert analysis.json()["provider"] == "rules"
    assert len(client.get(detail_path).json()["agents"]) == 5
    assert client.post(f'/generate-report/{incident["id"]}').json() == analysis.json()
    teams = client.get("/resources").json()
    truck = next(team for team in teams if team["kind"] == "Fire Truck" and team["status"] == "Available")
    allocation = f'/allocate/{incident["id"]}'
    assert client.post(allocation, json={"team_id": truck["id"]}).status_code == 201
    assert client.post(allocation, json={"team_id": truck["id"]}).status_code == 409
    assert client.put(detail_path, json={"status": "Reported"}).status_code == 409
    response = client.put(detail_path, json={"status": "Resolved"})
    assert response.json()["status"] == "Resolved"
    assert response.json()["responded_at"] is not None
    assert client.post(allocation, json={"team_id": truck["id"]}).status_code == 409
    assert client.put(detail_path, json={"status": "Responding"}).status_code == 409
    assert client.get(detail_path).json()["assignments"][0]["released"]
    assert next(team for team in client.get("/resources").json() if team["id"] == truck["id"])["status"] == "Available"
    assert client.delete(detail_path).status_code == 204
    assert client.get(detail_path).status_code == 404
    assert any(log["action"] == "incident.delete" for log in client.get("/audit").json())


def test_roles_and_origins(admin_client):
    client = admin_client
    url = "/users"
    account = {"email": "citizen@example.org", "password": "Fictional-account-345", "role": "citizen"}
    assert client.post(url, json=account, headers={"Origin": "https://elsewhere.invalid"}).status_code == 403
    assert client.post(url, json=account).status_code == 201
    assert client.post(url, json=account).status_code == 409
    assert client.get(url).status_code == 200
    assert all("password_hash" not in user for user in client.get(url).json())
    other = TestClient(app)
    assert other.get("/incident").status_code == 401
    assert other.post("/auth/login", json={**account, "password": "invalid-123"}).status_code == 401
    assert other.post("/auth/login", json=account).status_code == 200
    assert other.get("/auth/me").json()["role"] == "citizen"
    assert other.get("/incident").json() == []
    assert other.get("/users").status_code == 403
    assert other.get("/resources").json() == []
    assert other.get("/incident/1").status_code == 404
    incident = other.post("/incident", json=REPORT).json()
    assert other.get(f'/incident/{incident["id"]}').status_code == 200
    assert other.post(f'/analyze/{incident["id"]}').status_code == 403
    assert other.post("/auth/logout").status_code == 204
    assert other.get("/auth/me").status_code == 401


def test_team_management_and_simulation(admin_client):
    client = admin_client
    position = {"latitude": 18.52, "longitude": 73.856, "status": "Available"}
    path = "/resources?name=Exercise%20Ambulance&kind=Ambulance"
    response = client.post(path, json=position)
    assert response.status_code == 201
    assert client.post(path, json=position).status_code == 409
    assert client.post("/resources?name=A&kind=Rocket", json=position).status_code == 422
    team_path = "/resources/" + str(response.json()["id"])
    assert client.put(team_path, json={**position, "status": "Assigned"}).status_code == 409
    assert client.put("/resources/98765", json=position).status_code == 404
    assert client.put(team_path, json={**position, "status": "Offline"}).json()["status"] == "Offline"
    response = client.post("/simulate", json={"category": "Earthquake", "count": 2})
    assert response.status_code == 201
    assert len(response.json()) == 2
    for item in response.json():
        assert item["simulated"] and item["category"] == "Earthquake"
        assert item["report"]["provider"] == "rules"


def test_public_registration_creates_a_citizen_session(client):
    visitor = TestClient(app)
    credentials = {"email": "New.Reporter@example.org", "password": "Fictional-password-902"}
    assert visitor.post("/auth/register", json={**credentials, "role": "admin"}).status_code == 422
    assert visitor.post("/auth/register", json={**credentials, "password": "too-short"}).status_code == 422
    response = visitor.post("/auth/register", json=credentials)
    assert response.status_code == 201
    assert response.json() == {
        "id": response.json()["id"], "email": credentials["email"].lower(), "role": "citizen"
    }
    assert "HttpOnly" in response.headers["set-cookie"]
    assert visitor.get("/auth/me").json() == response.json()
    assert visitor.get("/incident").json() == []
    assert visitor.get("/users").status_code == 403
    assert visitor.post("/auth/register", json={**credentials, "email": credentials["email"].upper()}).status_code == 409
    assert visitor.post("/auth/logout").status_code == 204
    assert visitor.post("/auth/login", json=credentials).status_code == 200


def test_incident_source_distinguishes_demo_submissions_from_simulations(admin_client):
    client = admin_client
    submitted = client.post("/incident", json=REPORT).json()
    tagged = client.post("/incident", json={**REPORT, "reported_category": "Flood"}).json()
    generated = client.post("/simulate", json={"category": "Fire", "count": 1}).json()[0]
    earthquake = client.post("/simulate", json={"category": "Earthquake", "count": 1}).json()[0]
    try:
        assert submitted["simulated"] and generated["simulated"]
        assert submitted["source"] == "submitted"
        assert generated["source"] == "simulation"
        for record, source in ((submitted, "submitted"), (generated, "simulation")):
            filtered = client.get("/incident", params={"source": source}).json()
            assert record["id"] in {item["id"] for item in filtered}
            assert all(item["source"] == source for item in filtered)
            assert client.get(f'/incident/{record["id"]}').json()["source"] == source
        assessment = client.post(f'/analyze/{submitted["id"]}').json()
        assert assessment["category"] == "Fire"
        fires = client.get("/incident", params={"simulation_type": "Fire"}).json()
        assert generated["id"] in {item["id"] for item in fires}
        assert all(item["source"] == "simulation" and item["category"] == "Fire" for item in fires)
        earthquakes = client.get("/incident", params={"simulation_type": "Earthquake"}).json()
        assert earthquake["id"] in {item["id"] for item in earthquakes}
        assert all(item["source"] == "simulation" and item["category"] == "Earthquake" for item in earthquakes)
        assert client.get("/incident", params={"simulation_type": "Unclassified"}).status_code == 422
        assert tagged["severity"] == "Pending" and tagged["reported_category"] == "Flood"
        floods = client.get("/incident", params={"submitted_type": "Flood"}).json()
        assert tagged["id"] in {item["id"] for item in floods}
        assert all(item["source"] == "submitted" for item in floods)
        assert client.post(f'/analyze/{tagged["id"]}').json()["category"] == "Fire"
        assert tagged["id"] in {item["id"] for item in client.get("/incident?submitted_type=Flood").json()}
        fires = client.get("/incident?submitted_type=Fire").json()
        assert submitted["id"] in {item["id"] for item in fires}
        assert tagged["id"] not in {item["id"] for item in fires}
        assert all(item["source"] == "submitted" for item in fires)
        combined = client.get("/incident", params={"incident_type": "Fire"}).json()
        assert {submitted["id"], generated["id"]} <= {item["id"] for item in combined}
        assert tagged["id"] not in {item["id"] for item in combined}
        for source, record in (("submitted", submitted), ("simulation", generated)):
            filtered = client.get("/incident", params={"source": source, "incident_type": "Fire"}).json()
            assert record["id"] in {item["id"] for item in filtered}
            assert all(item["source"] == source for item in filtered)
        assert client.get("/incident?submitted_type=Unclassified").status_code == 422
        assert client.post("/incident", json={**REPORT, "reported_category": "Unknown"}).status_code == 422
    finally:
        for record in (submitted, tagged, generated, earthquake):
            assert client.delete(f'/incident/{record["id"]}').status_code == 204
