import asyncio
import logging
import os
from contextlib import asynccontextmanager, suppress
from typing import Literal

from fastapi import (
    Depends,
    FastAPI,
    File,
    HTTPException,
    Request,
    Response,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from prometheus_client import Counter, make_asgi_app
from sqlalchemy import func, select, text, update
from sqlalchemy.exc import IntegrityError

from . import events
from .auth import (
    PASSWORDS,
    SESSION_COOKIE,
    account,
    admin,
    authenticate,
    database,
    issue_token,
    operator,
    same_origin,
    verify_token,
)
from .config import COOKIE_SECURE, DEMO_MODE, JWT_SECRET
from .db import (
    AgentLog,
    Assignment,
    AuditLog,
    Incident,
    IncidentImage,
    SessionLocal,
    Team,
    User,
    engine,
    migrate_sqlite_demo,
    now,
)
from .demo import TEAM_KINDS, bootstrap, sample_incident
from .hazards import monitor_from_environment
from .incidents import INCIDENT_SOURCE, audit, get_incident, prepare_image, release_teams, row, run_analysis
from .schemas import (
    AllocateInput,
    Credentials,
    IncidentInput,
    IncidentType,
    NewUser,
    Registration,
    SimulationInput,
    StatusInput,
    TeamUpdate,
)

logger = logging.getLogger(__name__)
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
HTTP_REQUESTS = Counter("resqai_http_requests_total", "HTTP responses by status", ["method", "status"])


@asynccontextmanager
async def lifespan(application):
    if len(JWT_SECRET) < 32:
        raise RuntimeError("Configure JWT_SECRET with at least 32 random characters.")
    if DEMO_MODE and engine.dialect.name == "sqlite":
        migrate_sqlite_demo()
    with SessionLocal() as db:
        bootstrap(db, DEMO_MODE, run_analysis)
    events.loop = asyncio.get_running_loop()
    monitor = monitor_from_environment()
    application.state.hazard_monitor = monitor
    tasks = (asyncio.create_task(events.consume()), asyncio.create_task(monitor.run()))
    try:
        yield
    finally:
        for task in tasks:
            task.cancel()
        for task in tasks:
            with suppress(asyncio.CancelledError):
                await task
        events.loop = None


app = FastAPI(
    title="ResQAI API",
    version="1.0.0",
    root_path=os.getenv("API_ROOT_PATH", ""),
    lifespan=lifespan,
    dependencies=[Depends(same_origin)],
)
app.mount("/metrics", make_asgi_app())


@app.middleware("http")
async def track_requests(request, call_next):
    try:
        response = await call_next(request)
    except Exception:
        HTTP_REQUESTS.labels(request.method, "500").inc()
        raise
    HTTP_REQUESTS.labels(request.method, str(response.status_code)).inc()
    return response


if os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT"):
    tracer = TracerProvider(resource=Resource.create({"service.name": "resqai-api"}))
    tracer.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    FastAPIInstrumentor.instrument_app(app, tracer_provider=tracer, excluded_urls="health,metrics")


@app.get("/health")
def health(db=Depends(database)):
    db.execute(text("SELECT 1"))
    return {"status": "ok"}


@app.get("/hazards")
async def hazards(request: Request, _user=Depends(account)):
    return request.app.state.hazard_monitor.snapshot()


def start_session(user: User, response: Response):
    response.set_cookie(SESSION_COOKIE, issue_token(user), httponly=True, secure=COOKIE_SECURE,
                        samesite="strict", max_age=14400)
    return row(user, "password_hash")


def persist_account(db, data: Credentials, role: str, actor: User | None = None):
    user = User(email=data.email.casefold(), role=role, password_hash=PASSWORDS.hash(data.password))
    db.add(user)
    try:
        db.flush()
        audit(db, actor or user, f"user.create:{user.email}" if actor else "user.register")
        db.commit()
    except IntegrityError as exc:
        raise HTTPException(409, "An account already uses this email.") from exc
    return user


@app.post("/auth/login")
def login(data: Credentials, response: Response, db=Depends(database)):
    return start_session(authenticate(db, data.email, data.password), response)


@app.post("/auth/register", status_code=201)
def register(data: Registration, response: Response, db=Depends(database)):
    return start_session(persist_account(db, data, role="citizen"), response)


@app.post("/auth/logout", status_code=204)
def logout(response: Response):
    response.delete_cookie(SESSION_COOKIE, httponly=True, secure=COOKIE_SECURE, samesite="strict")


@app.get("/auth/me")
def me(user=Depends(account)):
    return row(user, "password_hash")


@app.get("/config")
def config(_user=Depends(account)):
    return {"demo": DEMO_MODE}


@app.get("/users")
def users(_user=Depends(admin), db=Depends(database)):
    return [row(user, "password_hash") for user in db.scalars(select(User).order_by(User.email).limit(500))]


@app.post("/users", status_code=201)
def create_user(data: NewUser, actor=Depends(admin), db=Depends(database)):
    if len(data.password) < 12:
        raise HTTPException(422, "Use at least 12 characters.")
    return row(persist_account(db, data, role=data.role, actor=actor), "password_hash")


@app.get("/audit")
def audit_entries(_user=Depends(admin), db=Depends(database)):
    return [row(entry) for entry in db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(30))]


@app.get("/incident")
def list_incidents(
    source: Literal["simulation", "submitted"] | None = None,
    incident_type: IncidentType | None = None,
    simulation_type: IncidentType | None = None,
    submitted_type: IncidentType | None = None,
    user=Depends(account),
    db=Depends(database),
):
    query = select(Incident, INCIDENT_SOURCE)
    if user.role == "citizen":
        query = query.where(Incident.reporter_id == user.id)
    if source is not None:
        query = query.where(INCIDENT_SOURCE == source)
    display_category = func.coalesce(Incident.reported_category, Incident.category)
    if incident_type is not None:
        query = query.where(display_category == incident_type)
    if simulation_type is not None:
        query = query.where(INCIDENT_SOURCE == "simulation", Incident.category == simulation_type)
    if submitted_type is not None:
        query = query.where(
            INCIDENT_SOURCE == "submitted",
            display_category == submitted_type,
        )
    return [
        {**row(item, "report"), "source": item_source}
        for item, item_source in db.execute(query.order_by(Incident.id.desc()).limit(250))
    ]


@app.post("/incident", status_code=201)
def create_incident(data: IncidentInput, user=Depends(account), db=Depends(database)):
    incident = Incident(**data.model_dump(), reporter_id=user.id, simulated=DEMO_MODE)
    db.add(incident)
    db.flush()
    audit(db, user, "incident.create", incident.id)
    db.commit()
    events.publish("incident.created")
    return {**row(incident), "source": "submitted"}


@app.get("/incident/{incident_id}")
def incident_detail(incident_id: int, user=Depends(account), db=Depends(database)):
    incident = get_incident(db, incident_id, user)
    return {
        **row(incident),
        "source": db.scalar(select(INCIDENT_SOURCE).where(Incident.id == incident_id)),
        "images": list(db.scalars(select(IncidentImage.id).where(IncidentImage.incident_id == incident.id))),
        "agents": [row(item) for item in db.scalars(
            select(AgentLog).where(AgentLog.incident_id == incident.id).order_by(AgentLog.id.desc()).limit(5))][::-1],
        "assignments": [{"id": a.id, "team": t.name, "team_id": t.id, "released": bool(a.released_at)}
                        for a, t in db.execute(select(Assignment, Team).join(Team)
                                              .where(Assignment.incident_id == incident.id).order_by(Assignment.id))],
    }


@app.put("/incident/{incident_id}")
def change_status(incident_id: int, data: StatusInput, user=Depends(operator), db=Depends(database)):
    incident = get_incident(db, incident_id, user, lock=True)
    if incident.status == "Resolved" and data.status != "Resolved":
        raise HTTPException(409, "Resolved incidents cannot be reopened.")
    if incident.status == "Responding" and data.status == "Reported":
        raise HTTPException(409, "An active response cannot be reset to Reported.")
    if data.status == "Resolved":
        release_teams(db, incident.id)
    if data.status == "Responding" and incident.responded_at is None:
        incident.responded_at = now()
    incident.status = data.status
    audit(db, user, f"incident.status:{data.status}", incident.id)
    db.commit()
    events.publish("incident.updated", "team.status")
    return row(incident)


@app.delete("/incident/{incident_id}", status_code=204)
def delete_incident(incident_id: int, user=Depends(admin), db=Depends(database)):
    incident = get_incident(db, incident_id, user, lock=True)
    release_teams(db, incident.id)
    audit(db, user, "incident.delete", incident.id)
    db.delete(incident)
    db.commit()
    events.publish("incident.deleted", "team.status")


@app.post("/incident/{incident_id}/images", status_code=201)
def upload_image(incident_id: int, image: UploadFile = File(), user=Depends(account), db=Depends(database)):
    incident = get_incident(db, incident_id, user, lock=True)
    if user.role != "admin" and incident.reporter_id != user.id:
        raise HTTPException(403, "Only the reporter or an administrator can add photos.")
    count = len(list(db.scalars(select(IncidentImage.id).where(IncidentImage.incident_id == incident.id).limit(5))))
    if count >= 5:
        raise HTTPException(409, "This incident already has five photos.")
    photo = IncidentImage(incident_id=incident.id, content=prepare_image(image.file.read(5 * 1024 * 1024 + 1)),
                          mime="image/jpeg")
    db.add(photo)
    audit(db, user, "incident.photo", incident.id)
    db.commit()
    events.publish("incident.updated")
    return {"id": photo.id}


@app.get("/incident/{incident_id}/images/{image_id}")
def view_image(incident_id: int, image_id: int, user=Depends(account), db=Depends(database)):
    get_incident(db, incident_id, user)
    image = db.get(IncidentImage, image_id)
    if image is None or image.incident_id != incident_id:
        raise HTTPException(404, "Photo not found.")
    return Response(image.content, media_type=image.mime,
                    headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


@app.post("/analyze/{incident_id}")
def analyze(incident_id: int, user=Depends(operator), db=Depends(database)):
    incident = get_incident(db, incident_id, user, lock=True)
    try:
        run_analysis(db, incident)
    except Exception as exc:
        logger.exception("Incident workflow failed for incident %s", incident_id)
        raise HTTPException(503, "Analysis failed. You can retry the workflow.") from exc
    audit(db, user, "incident.analyze", incident.id)
    db.commit()
    events.publish("severity.changed")
    return incident.report


@app.get("/resources")
def resources(user=Depends(account), db=Depends(database)):
    if user.role == "citizen":
        return []
    return [row(team) for team in db.scalars(select(Team).order_by(Team.name))]


@app.post("/resources", status_code=201)
def create_team(name: str, kind: str, data: TeamUpdate, user=Depends(admin), db=Depends(database)):
    if kind not in TEAM_KINDS or not 2 <= len(name.strip()) <= 100 or data.status == "Assigned":
        raise HTTPException(422, "Provide a team name, supported resource kind, and an initial status.")
    team = Team(name=name.strip(), kind=kind, **data.model_dump())
    db.add(team)
    audit(db, user, f"team.create:{team.name}")
    try:
        db.commit()
    except IntegrityError as exc:
        raise HTTPException(409, "A team with that name already exists.") from exc
    events.publish("team.status")
    return row(team)


@app.put("/resources/{team_id}")
def change_team(team_id: int, data: TeamUpdate, user=Depends(operator), db=Depends(database)):
    team = db.scalar(select(Team).where(Team.id == team_id).with_for_update())
    if team is None:
        raise HTTPException(404, "Team not found.")
    if (team.status == "Assigned") != (data.status == "Assigned"):
        raise HTTPException(409, "Use the incident assignment workflow to change assigned status.")
    team.latitude, team.longitude, team.status = data.latitude, data.longitude, data.status
    audit(db, user, f"team.update:{team.id}")
    db.commit()
    events.publish("team.status")
    return row(team)


@app.post("/allocate/{incident_id}", status_code=201)
def allocate(incident_id: int, data: AllocateInput, user=Depends(operator), db=Depends(database)):
    incident = get_incident(db, incident_id, user, lock=True)
    if incident.status == "Resolved":
        raise HTTPException(409, "This incident is resolved.")
    changed = db.execute(update(Team).where(Team.id == data.team_id, Team.status == "Available")
                         .values(status="Assigned"))
    if not changed.rowcount:
        raise HTTPException(409, "Team is unavailable.")
    assignment = Assignment(incident_id=incident.id, team_id=data.team_id, assigned_by=user.id)
    db.add(assignment)
    incident.status = "Responding"
    incident.responded_at = incident.responded_at or now()
    audit(db, user, f"team.assign:{data.team_id}", incident.id)
    db.commit()
    events.publish("resource.assigned", "team.status")
    return row(assignment)


@app.post("/generate-report/{incident_id}")
def report(incident_id: int, user=Depends(operator), db=Depends(database)):
    incident = get_incident(db, incident_id, user)
    if incident.report is None:
        raise HTTPException(409, "Run analysis first.")
    return incident.report


@app.post("/simulate", status_code=201)
def simulate(data: SimulationInput, user=Depends(operator), db=Depends(database)):
    if not DEMO_MODE:
        raise HTTPException(404, "Simulation is available in demo mode.")
    result = []
    for _ in range(data.count):
        incident = sample_incident(data.category, user.id)
        db.add(incident)
        db.flush()
        run_analysis(db, incident)
        audit(db, user, "incident.simulate", incident.id)
        result.append({**row(incident), "source": "simulation"})
    db.commit()
    events.publish("incident.created", "severity.changed")
    return result


@app.websocket("/ws")
async def websocket(socket: WebSocket):
    origin = socket.headers.get("origin")
    scheme = "https" if socket.url.scheme == "wss" else "http"
    expected = os.getenv("PUBLIC_ORIGIN") or f'{scheme}://{socket.headers.get("host")}'
    if origin != expected:
        await socket.close(code=1008)
        return
    try:
        with SessionLocal() as db:
            verify_token(socket.cookies.get(SESSION_COOKIE), db)
    except HTTPException:
        await socket.close(code=1008)
        return
    await socket.accept()
    queue: asyncio.Queue = asyncio.Queue(maxsize=16)
    events.subscribers.add(queue)
    try:
        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=20)
            except TimeoutError:
                event = {"type": "heartbeat"}
            with SessionLocal() as db:
                verify_token(socket.cookies.get(SESSION_COOKIE), db)
            await socket.send_json({"type": event["type"]})
    except HTTPException:
        await socket.close(code=1008)
    except (WebSocketDisconnect, OSError, RuntimeError):
        pass
    finally:
        events.subscribers.discard(queue)
