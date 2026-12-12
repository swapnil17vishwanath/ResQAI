BEGIN;

CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL,
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> 0001

CREATE TABLE response_teams (
    id SERIAL NOT NULL,
    name VARCHAR NOT NULL,
    kind VARCHAR NOT NULL,
    status VARCHAR NOT NULL,
    latitude FLOAT NOT NULL,
    longitude FLOAT NOT NULL,
    PRIMARY KEY (id),
    UNIQUE (name)
);

CREATE INDEX ix_response_teams_kind_status ON response_teams (kind, status);

CREATE TABLE users (
    id SERIAL NOT NULL,
    email TEXT NOT NULL,
    password_hash VARCHAR NOT NULL,
    role VARCHAR NOT NULL,
    PRIMARY KEY (id),
    UNIQUE (email)
);

CREATE TABLE audit_logs (
    id SERIAL NOT NULL,
    actor_id INTEGER NOT NULL,
    incident_id INTEGER,
    action VARCHAR NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(actor_id) REFERENCES users (id)
);

CREATE INDEX ix_audit_logs_actor_id ON audit_logs (actor_id);

CREATE INDEX ix_audit_logs_incident_id ON audit_logs (incident_id);

CREATE TABLE incidents (
    id SERIAL NOT NULL,
    reporter_id INTEGER NOT NULL,
    title VARCHAR NOT NULL,
    description TEXT NOT NULL,
    location VARCHAR NOT NULL,
    latitude FLOAT NOT NULL,
    longitude FLOAT NOT NULL,
    people INTEGER NOT NULL,
    injuries INTEGER NOT NULL,
    location_risk INTEGER NOT NULL,
    weather INTEGER NOT NULL,
    damage INTEGER NOT NULL,
    category VARCHAR NOT NULL,
    severity VARCHAR NOT NULL,
    score INTEGER,
    status VARCHAR NOT NULL,
    simulated BOOLEAN NOT NULL,
    report JSON,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    responded_at TIMESTAMP WITH TIME ZONE,
    PRIMARY KEY (id),
    FOREIGN KEY(reporter_id) REFERENCES users (id)
);

CREATE INDEX ix_incidents_created_at ON incidents (created_at);

CREATE INDEX ix_incidents_reporter_id ON incidents (reporter_id);

CREATE INDEX ix_incidents_status_severity ON incidents (status, severity);

CREATE TABLE agent_logs (
    id SERIAL NOT NULL,
    incident_id INTEGER NOT NULL,
    node VARCHAR NOT NULL,
    duration_ms INTEGER NOT NULL,
    outcome VARCHAR NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(incident_id) REFERENCES incidents (id) ON DELETE CASCADE
);

CREATE INDEX ix_agent_logs_incident_id ON agent_logs (incident_id);

CREATE TABLE incident_images (
    id SERIAL NOT NULL,
    incident_id INTEGER NOT NULL,
    content BYTEA NOT NULL,
    mime VARCHAR NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(incident_id) REFERENCES incidents (id) ON DELETE CASCADE
);

CREATE INDEX ix_incident_images_incident_id ON incident_images (incident_id);

CREATE TABLE resource_assignments (
    id SERIAL NOT NULL,
    incident_id INTEGER NOT NULL,
    team_id INTEGER NOT NULL,
    assigned_by INTEGER NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    released_at TIMESTAMP WITH TIME ZONE,
    PRIMARY KEY (id),
    FOREIGN KEY(assigned_by) REFERENCES users (id),
    FOREIGN KEY(incident_id) REFERENCES incidents (id) ON DELETE CASCADE,
    FOREIGN KEY(team_id) REFERENCES response_teams (id)
);

CREATE INDEX ix_resource_assignments_incident_id ON resource_assignments (incident_id);

CREATE INDEX ix_resource_assignments_team_id ON resource_assignments (team_id);

CREATE TABLE severity_assessments (
    id SERIAL NOT NULL,
    incident_id INTEGER NOT NULL,
    score INTEGER NOT NULL,
    severity VARCHAR NOT NULL,
    factors JSON NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(incident_id) REFERENCES incidents (id) ON DELETE CASCADE
);

CREATE INDEX ix_severity_assessments_incident_id ON severity_assessments (incident_id);

INSERT INTO alembic_version (version_num) VALUES ('0001') RETURNING alembic_version.version_num;

-- Running upgrade 0001 -> 0002

ALTER TABLE incidents ADD COLUMN reported_category VARCHAR;

UPDATE alembic_version SET version_num='0002' WHERE alembic_version.version_num = '0001';

COMMIT;
