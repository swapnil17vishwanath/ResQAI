\set ON_ERROR_STOP on
-- PostgreSQL only. Creates temporary fixture writes, then rolls them all back.
-- Use a fresh migrated QA database, with the disposable fixture user below permitted.
BEGIN;

DO $qa$
DECLARE
    owner bigint;
    report_id bigint;
    team bigint;
    before_count integer;
    ignored integer;
    name text;
BEGIN
    FOREACH name IN ARRAY ARRAY['users', 'incidents', 'incident_images', 'severity_assessments',
            'response_teams', 'resource_assignments', 'agent_logs', 'audit_logs']
    LOOP
        IF to_regclass(name) IS NULL THEN
            RAISE EXCEPTION 'Missing expected relation: %', name;
        END IF;
    END LOOP;

    FOREACH name IN ARRAY ARRAY['ix_incidents_status_severity', 'ix_incidents_reporter_id',
            'ix_incident_images_incident_id', 'ix_response_teams_kind_status',
            'ix_resource_assignments_incident_id', 'ix_audit_logs_incident_id']
    LOOP
        IF to_regclass(name) IS NULL THEN
            RAISE EXCEPTION 'Missing expected index: %', name;
        END IF;
    END LOOP;

    INSERT INTO users(email, password_hash, role)
    VALUES ('sql-fixture@example.invalid', 'inert-qa-fixture', 'citizen') RETURNING id INTO owner;

    BEGIN
        INSERT INTO users(email, password_hash, role)
        VALUES ('sql-fixture@example.invalid', 'inert-qa-fixture', 'citizen');
        RAISE EXCEPTION 'Unique email constraint not enforced';
    EXCEPTION WHEN unique_violation THEN
        NULL;
    END;

    INSERT INTO incidents(reporter_id, title, description, location, latitude, longitude, people, injuries,
                         location_risk, weather, damage, category, severity, status, simulated, created_at)
    VALUES (owner, 'QA case', 'Fictional incident used only for rollback validation.', 'QA', 18.52, 73.86,
            0, 0, 0, 0, 0, 'Unclassified', 'Pending', 'Reported', true, CURRENT_TIMESTAMP)
    RETURNING id INTO report_id;

    INSERT INTO incident_images(incident_id, content, mime)
    VALUES (report_id, decode('0001', 'hex'), 'image/jpeg');
    INSERT INTO severity_assessments(incident_id, score, severity, factors, created_at)
    VALUES (report_id, 0, 'Low', '{}'::json, CURRENT_TIMESTAMP);
    INSERT INTO response_teams(name, kind, status, latitude, longitude)
    VALUES ('QA test team', 'Rescue Team', 'Assigned', 18.52, 73.86) RETURNING id INTO team;
    INSERT INTO resource_assignments(incident_id, team_id, assigned_by, created_at)
    VALUES (report_id, team, owner, CURRENT_TIMESTAMP);
    INSERT INTO agent_logs(incident_id, node, duration_ms, outcome, created_at)
    VALUES (report_id, 'qa-fixture', 1, 'success', CURRENT_TIMESTAMP);
    INSERT INTO audit_logs(actor_id, incident_id, action, created_at)
    VALUES (owner, report_id, 'qa.create', CURRENT_TIMESTAMP);

    UPDATE incidents SET status = 'Responding' WHERE id = report_id;
    IF NOT EXISTS (SELECT 1 FROM incidents WHERE id = report_id AND status = 'Responding') THEN
        RAISE EXCEPTION 'Incident status update not visible';
    END IF;

    SELECT count(*) INTO before_count FROM incident_images WHERE incident_id = report_id;
    BEGIN
        INSERT INTO incident_images(incident_id, content, mime)
        VALUES (report_id, decode('ff', 'hex'), 'image/jpeg');
        RAISE SQLSTATE 'P9999' USING MESSAGE = 'QA rollback exercise';
    EXCEPTION WHEN SQLSTATE 'P9999' THEN
        NULL;
    END;
    SELECT count(*) INTO ignored FROM incident_images WHERE incident_id = report_id;
    IF ignored <> before_count THEN
        RAISE EXCEPTION 'Subtransaction rollback did not restore image count';
    END IF;

    DELETE FROM incidents WHERE id = report_id;
    IF EXISTS (SELECT 1 FROM incident_images WHERE incident_id = report_id)
        OR EXISTS (SELECT 1 FROM severity_assessments WHERE incident_id = report_id)
        OR EXISTS (SELECT 1 FROM agent_logs WHERE incident_id = report_id)
        OR EXISTS (SELECT 1 FROM resource_assignments WHERE incident_id = report_id) THEN
        RAISE EXCEPTION 'Incident child deletion is inconsistent';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM audit_logs WHERE incident_id = report_id) THEN
        RAISE EXCEPTION 'Incident deletion removed independent audit history';
    END IF;

    BEGIN
        INSERT INTO incident_images(incident_id, content, mime)
        VALUES (report_id, decode('01', 'hex'), 'image/jpeg');
        RAISE EXCEPTION 'Image ownership foreign key not enforced';
    EXCEPTION WHEN foreign_key_violation THEN
        NULL;
    END;
END
$qa$;

ROLLBACK;
