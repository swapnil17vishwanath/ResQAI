from io import BytesIO

from fastapi import HTTPException
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import case, select, update

from .db import AgentLog, Assignment, AuditLog, Incident, IncidentImage, SeverityAssessment, Team, now
from .workflow import run_workflow

SUBMITTED_INCIDENT = select(AuditLog.id).where(
    AuditLog.incident_id == Incident.id, AuditLog.action == "incident.create"
).correlate(Incident).exists()

# Demo submissions carry the simulated flag to keep their evidence away from live AI.
INCIDENT_SOURCE = case((Incident.simulated & ~SUBMITTED_INCIDENT, "simulation"), else_="submitted")


def row(model, *omit):
    result = {column.key: getattr(model, column.key) for column in model.__table__.columns if column.key not in omit}
    for key, value in result.items():
        if hasattr(value, "isoformat") and value.tzinfo is None:
            result[key] = value.isoformat() + "+00:00"
    return result


def get_incident(db, incident_id, user, lock=False):
    query = select(Incident).where(Incident.id == incident_id)
    if user.role == "citizen":
        query = query.where(Incident.reporter_id == user.id)
    incident = db.scalar(query.with_for_update() if lock else query)
    if incident is None:
        raise HTTPException(404, "Incident not found.")
    return incident


def run_analysis(db, incident):
    image = db.scalar(select(IncidentImage).where(IncidentImage.incident_id == incident.id)
                      .order_by(IncidentImage.id.desc()).limit(1))
    state = run_workflow({"incident": row(incident), "image": (image.content, image.mime) if image else None})
    incident.category = state["category"]
    incident.score = state["score"]
    incident.severity = state["severity"]
    incident.report = state["report"]
    db.add(SeverityAssessment(incident_id=incident.id, score=incident.score,
                              severity=incident.severity, factors=state["factors"]))
    db.add_all(AgentLog(incident_id=incident.id, **entry) for entry in state["logs"])


def audit(db, user, action, incident_id=None):
    db.add(AuditLog(actor_id=user.id, incident_id=incident_id, action=action))


def release_teams(db, incident_id):
    active = list(db.scalars(select(Assignment).where(
        Assignment.incident_id == incident_id, Assignment.released_at.is_(None))))
    if active:
        ids = [assignment.team_id for assignment in active]
        db.execute(update(Team).where(Team.id.in_(ids)).values(status="Available"))
        for assignment in active:
            assignment.released_at = now()


def prepare_image(data: bytes):
    if len(data) > 5 * 1024 * 1024:
        raise HTTPException(413, "Images are limited to 5 MB.")
    try:
        with Image.open(BytesIO(data)) as original:
            if original.format not in ("JPEG", "PNG", "WEBP") or original.width * original.height > 24_000_000:
                raise ValueError("Unsupported format or dimensions")
            image = ImageOps.exif_transpose(original).convert("RGB")
            image.thumbnail((1600, 1600))
            sanitized = BytesIO()
            image.save(sanitized, format="JPEG", quality=85)
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as exc:
        raise HTTPException(422, "Provide a valid JPEG, PNG, or WebP image up to 24 megapixels.") from exc
    return sanitized.getvalue()
