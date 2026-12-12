"""Build a Postman 2.1 collection for a disposable ResQAI demo instance."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SECRET = {"email": "{{admin_email}}", "password": "{{admin_password}}"}
VISITOR = {"email": "{{citizen_email}}", "password": "{{citizen_password}}"}
REPORT = {
    "title": "Postman QA fire report", "description": "Exercise report: fire inside an unoccupied hall.",
    "location": "QA training sector", "latitude": 18.52, "longitude": 73.856, "people": 100,
    "injuries": 20, "location_risk": 5, "weather": 5, "damage": 5,
}
ACCOUNT = "const body=pm.response.json(); pm.expect(body).to.include.keys('id','email','role'); pm.expect(body).not.to.have.property('password_hash');"
SUBMIT = "const body=pm.response.json(); pm.expect(body.status).to.equal('Reported'); pm.collectionVariables.set('incident_id',body.id);"
SESSION = "const cookie=pm.response.headers.get('Set-Cookie'); pm.expect(cookie).to.include('HttpOnly'); pm.expect(cookie.toLowerCase()).to.include('samesite=strict');"
ERROR = "pm.expect(pm.response.json()).to.have.property('detail');"
ID = "/incident/{{incident_id}}"


def tests(*lines, event="test"):
    return {"listen": event, "script": {"type": "text/javascript", "exec": list(lines)}}


def request(name, method, path, status, body=None, *checks, headers=None, before=None):
    headers = [{"key": key, "value": value} for key, value in (headers or {}).items()]
    item = {"method": method, "header": headers, "url": "{{base_url}}" + path}
    if body is not None:
        headers.append({"key": "Content-Type", "value": "application/json"})
        item["body"] = {"mode": "raw", "raw": json.dumps(body)}
    assertions = [f"pm.test('HTTP {status}', () => pm.response.to.have.status({status}));"]
    if status != 204:
        assertions.append("pm.test('JSON response', () => pm.expect(pm.response.headers.get('Content-Type')).to.include('application/json'));")
    if status >= 400:
        assertions.append("pm.test('Error body has detail', () => {" + ERROR + "});")
    assertions.extend(f"pm.test('Contract {index}', () => {{ {check} }});" for index, check in enumerate(checks, 1))
    events = [tests(*assertions)]
    if before:
        events.insert(0, tests(before, event="prerequest"))
    return {"name": name, "request": item, "event": events}


def folder(name, *items):
    return {"name": name, "item": list(items)}


COLLECTION = {
    "info": {
        "name": "ResQAI QA API lifecycle",
        "description": "Run in order with cookie persistence against an isolated ResQAI demo stack. This collection creates synthetic reports and modifies demo team state.",
        "schema": "https://schema.postman.com/json/collection/v2.1.0/collection.json",
    },
    "variable": [{"key": key, "value": value} for key, value in {
        "base_url": "http://127.0.0.1:8012/api", "admin_email": "operator@resqai.local", "admin_password": "",
        "citizen_email": "", "citizen_password": "QA-fixture-only-9144", "incident_id": "", "team_id": "",
    }.items()],
    "event": [tests(
        "const url=pm.variables.replaceIn('{{base_url}}');",
        r"if (!/^http:\/\/(127\.0\.0\.1|localhost)(:\d+)?\/api\/?$/.test(url)) throw new Error('Use a loopback QA instance');",
        event="prerequest",
    )],
    "item": [
        folder("Authentication and role boundaries",
            request("Health", "GET", "/health", 200, None, "pm.expect(pm.response.json()).to.deep.equal({status:'ok'});"),
            request("Clear existing cookie", "POST", "/auth/logout", 204),
            request("Guest cannot read incidents", "GET", "/incident", 401),
            request("Invalid email is rejected", "POST", "/auth/register", 422, {**VISITOR, "email":"invalid"}),
            request("Citizen registration", "POST", "/auth/register", 201, VISITOR, ACCOUNT, SESSION,
                    "pm.expect(pm.response.json().role).to.equal('citizen');",
                    before="pm.collectionVariables.set('citizen_email','postman-'+Date.now()+'@example.org');"),
            request("Current user is a citizen", "GET", "/auth/me", 200, None, ACCOUNT,
                    "pm.expect(pm.response.json().role).to.equal('citizen');"),
            request("Duplicate registration", "POST", "/auth/register", 409, VISITOR),
            request("Citizen cannot list accounts", "GET", "/users", 403),
            request("Citizen cannot view audit log", "GET", "/audit", 403),
            request("New citizen has an empty feed", "GET", "/incident", 200, None,
                    "pm.expect(pm.response.json()).to.deep.equal([]);"),
            request("Citizen logout", "POST", "/auth/logout", 204),
            request("Incorrect password", "POST", "/auth/login", 401, {**VISITOR, "password":"wrong-fixture-9144"}),
            request("Citizen can sign in again", "POST", "/auth/login", 200, VISITOR, ACCOUNT, SESSION),
            request("Citizen submit invalid location", "POST", "/incident", 422, {**REPORT, "latitude": 91}),
            request("Citizen creates incident", "POST", "/incident", 201, REPORT, SUBMIT),
            request("Citizen reads owned incident", "GET", ID, 200, None,
                    "const body=pm.response.json(); pm.expect(body.images).to.deep.equal([]); pm.expect(body.severity).to.equal('Pending');"),
            request("Citizen cannot initiate analysis", "POST", "/analyze/{{incident_id}}", 403),
            request("Citizen cannot delete incident", "DELETE", ID, 403),
            request("Close citizen session", "POST", "/auth/logout", 204),
        ),
        folder("Operator workflow and dashboard data",
            request("Administrator sign-in", "POST", "/auth/login", 200, SECRET, ACCOUNT, SESSION,
                    "pm.expect(pm.response.json().role).to.equal('admin');"),
            request("App configuration", "GET", "/config", 200, None,
                    "pm.expect(pm.response.json().demo).to.equal(true);"),
            request("Reject cross-origin mutation", "POST", "/incident", 403, REPORT,
                    headers={"Origin":"http://unrelated.example"}),
            request("Dashboard incident feed", "GET", "/incident", 200, None,
                    "pm.expect(pm.response.json().some(item=>item.id===Number(pm.collectionVariables.get('incident_id')))).to.equal(true);"),
            request("Reject invalid incident transition", "PUT", ID, 422, {"status":"Finished"}),
            request("Report requires analysis", "POST", "/generate-report/{{incident_id}}", 409),
            request("Analyze and estimate severity", "POST", "/analyze/{{incident_id}}", 200, None,
                    "const r=pm.response.json(); pm.expect(r).to.include({category:'Fire',severity:'Critical',score:100}); pm.expect(r.plan).to.have.length(4);"),
            request("Stored executive report", "POST", "/generate-report/{{incident_id}}", 200, None,
                    "pm.expect(pm.response.json().resources).to.include('Fire Truck');"),
            request("Select available team", "GET", "/resources", 200, None,
                    "const t=pm.response.json().find(team=>team.status==='Available' && team.kind==='Fire Truck'); pm.expect(t).to.exist; pm.collectionVariables.set('team_id',t.id);"),
            request("Validate assignment request", "POST", "/allocate/{{incident_id}}", 422, {"team_id":"invalid"}),
            request("Approve resource allocation", "POST", "/allocate/{{incident_id}}", 201, {"team_id":"{{team_id}}"},
                    "pm.expect(pm.response.json().released_at).to.equal(null);"),
            request("Repeated claim conflicts", "POST", "/allocate/{{incident_id}}", 409, {"team_id":"{{team_id}}"}),
            request("Resolve incident", "PUT", ID, 200, {"status":"Resolved"},
                    "pm.expect(pm.response.json().status).to.equal('Resolved');"),
            request("Verify release", "GET", ID, 200, None,
                    "const body=pm.response.json(); pm.expect(body.agents).to.have.length(5); pm.expect(body.assignments[0].released).to.equal(true);"),
            request("Verify audit record", "GET", "/audit", 200, None,
                    "pm.expect(pm.response.json().some(a=>a.incident_id===Number(pm.collectionVariables.get('incident_id')) && a.action==='incident.status:Resolved')).to.equal(true);"),
            request("Remove only the generated incident", "DELETE", ID, 204),
            request("Deleted incident returns 404", "GET", ID, 404),
            request("Logout", "POST", "/auth/logout", 204),
        ),
    ],
}

if __name__ == "__main__":
    (ROOT / "ResQAI.postman_collection.json").write_text(json.dumps(COLLECTION, indent=2) + "\n", encoding="utf-8")
