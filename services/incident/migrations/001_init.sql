-- Incident Service : incidents, commentaires, règles SLA (schéma "incident")
CREATE TABLE IF NOT EXISTS sla_rules (
    severity            VARCHAR(10) PRIMARY KEY CHECK (severity IN ('low', 'medium', 'high', 'critical')),
    response_minutes    INT NOT NULL CHECK (response_minutes > 0),
    resolution_minutes  INT NOT NULL CHECK (resolution_minutes > 0),
    CONSTRAINT sla_order CHECK (resolution_minutes >= response_minutes)
);

CREATE SEQUENCE IF NOT EXISTS incident_ref_seq START 1001;

CREATE TABLE IF NOT EXISTS incidents (
    id                SERIAL PRIMARY KEY,
    reference         VARCHAR(20)  NOT NULL UNIQUE DEFAULT ('INC-' || nextval('incident_ref_seq')),
    title             VARCHAR(200) NOT NULL,
    description       TEXT         NOT NULL DEFAULT '',
    severity          VARCHAR(10)  NOT NULL CHECK (severity IN ('low', 'medium', 'high', 'critical')),
    status            VARCHAR(15)  NOT NULL DEFAULT 'open'
                      CHECK (status IN ('open', 'in_progress', 'resolved', 'closed')),
    source            VARCHAR(15)  NOT NULL DEFAULT 'manual' CHECK (source IN ('manual', 'monitoring')),
    alert_id          INT UNIQUE,
    service_name      VARCHAR(80),
    assignee_user_id  INT,
    assignee_name     VARCHAR(120),
    reporter_user_id  INT,
    reporter_name     VARCHAR(120) NOT NULL DEFAULT 'Supervision automatique',
    response_due_at   TIMESTAMPTZ  NOT NULL,
    resolution_due_at TIMESTAMPTZ  NOT NULL,
    acknowledged_at   TIMESTAMPTZ,
    resolved_at       TIMESTAMPTZ,
    closed_at         TIMESTAMPTZ,
    resolution_note   TEXT,
    created_at        TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ  NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_incidents_status ON incidents(status, severity);
CREATE INDEX IF NOT EXISTS idx_incidents_assignee ON incidents(assignee_user_id);
CREATE INDEX IF NOT EXISTS idx_incidents_created ON incidents(created_at DESC);

CREATE TABLE IF NOT EXISTS incident_comments (
    id             SERIAL PRIMARY KEY,
    incident_id    INT          NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,
    author_user_id INT,
    author_name    VARCHAR(120) NOT NULL,
    body           TEXT         NOT NULL,
    kind           VARCHAR(10)  NOT NULL DEFAULT 'comment' CHECK (kind IN ('comment', 'system')),
    created_at     TIMESTAMPTZ  NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_comments_incident ON incident_comments(incident_id, created_at);

INSERT INTO sla_rules(severity, response_minutes, resolution_minutes) VALUES
  ('critical', 15, 240), ('high', 60, 480), ('medium', 240, 1440), ('low', 480, 4320)
ON CONFLICT (severity) DO NOTHING;
