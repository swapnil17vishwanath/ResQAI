from datetime import datetime, timezone
from pathlib import Path

from alembic.config import Config
from sqlalchemy import JSON, DateTime, ForeignKey, Index, LargeBinary, Text, create_engine, inspect
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from alembic import command

from .config import DATABASE_URL


def now():
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(Text, unique=True)
    password_hash: Mapped[str]
    role: Mapped[str]


class Incident(Base):
    __tablename__ = "incidents"
    id: Mapped[int] = mapped_column(primary_key=True)
    reporter_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str]
    description: Mapped[str] = mapped_column(Text)
    location: Mapped[str]
    latitude: Mapped[float]
    longitude: Mapped[float]
    people: Mapped[int]
    injuries: Mapped[int]
    location_risk: Mapped[int]
    weather: Mapped[int]
    damage: Mapped[int]
    reported_category: Mapped[str | None]
    category: Mapped[str] = mapped_column(default="Unclassified")
    severity: Mapped[str] = mapped_column(default="Pending")
    score: Mapped[int | None]
    status: Mapped[str] = mapped_column(default="Reported")
    simulated: Mapped[bool] = mapped_column(default=False)
    report: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, index=True)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (Index("ix_incidents_status_severity", "status", "severity"),)


class IncidentImage(Base):
    __tablename__ = "incident_images"
    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), index=True)
    content: Mapped[bytes] = mapped_column(LargeBinary)
    mime: Mapped[str]


class SeverityAssessment(Base):
    __tablename__ = "severity_assessments"
    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), index=True)
    score: Mapped[int]
    severity: Mapped[str]
    factors: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Team(Base):
    __tablename__ = "response_teams"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(unique=True)
    kind: Mapped[str]
    status: Mapped[str] = mapped_column(default="Available")
    latitude: Mapped[float]
    longitude: Mapped[float]
    __table_args__ = (Index("ix_response_teams_kind_status", "kind", "status"),)


class Assignment(Base):
    __tablename__ = "resource_assignments"
    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), index=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("response_teams.id"), index=True)
    assigned_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AgentLog(Base):
    __tablename__ = "agent_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), index=True)
    node: Mapped[str]
    duration_ms: Mapped[int]
    outcome: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    actor_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    incident_id: Mapped[int | None] = mapped_column(index=True)
    action: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


engine = create_engine(DATABASE_URL, pool_pre_ping=True)
if DATABASE_URL.startswith("sqlite"):
    from sqlalchemy import event

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _record):
        connection.execute("PRAGMA foreign_keys=ON")


SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def migrate_sqlite_demo():
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    schema = inspect(engine)
    if schema.has_table("incidents") and not schema.has_table("alembic_version"):
        # Early local demos used create_all() for the initial schema.
        command.stamp(config, "0001")
    command.upgrade(config, "head")
