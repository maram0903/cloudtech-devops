-- Administration Service : départements, paramètres, journal d'audit (schéma "admin")
CREATE TABLE IF NOT EXISTS departments (
    id           SERIAL PRIMARY KEY,
    code         VARCHAR(12)  NOT NULL UNIQUE,
    name         VARCHAR(100) NOT NULL UNIQUE,
    description  TEXT         NOT NULL DEFAULT '',
    head_name    VARCHAR(120),
    location     VARCHAR(120),
    is_active    BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at   TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ  NOT NULL DEFAULT now(),
    CONSTRAINT departments_code_upper CHECK (code = upper(code))
);

CREATE TABLE IF NOT EXISTS settings (
    key         VARCHAR(80) PRIMARY KEY,
    value       JSONB       NOT NULL,
    label       VARCHAR(160) NOT NULL DEFAULT '',
    category    VARCHAR(40)  NOT NULL DEFAULT 'general',
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by  VARCHAR(160)
);

CREATE TABLE IF NOT EXISTS audit_events (
    id          BIGSERIAL PRIMARY KEY,
    ts          TIMESTAMPTZ  NOT NULL DEFAULT now(),
    service     VARCHAR(40)  NOT NULL,
    actor_id    INT,
    actor_email VARCHAR(160) NOT NULL DEFAULT 'system',
    action      VARCHAR(60)  NOT NULL,
    entity      VARCHAR(60)  NOT NULL,
    entity_id   VARCHAR(60),
    details     JSONB        NOT NULL DEFAULT '{}'::jsonb
);
CREATE INDEX IF NOT EXISTS idx_audit_ts ON audit_events(ts DESC);
CREATE INDEX IF NOT EXISTS idx_audit_service ON audit_events(service, ts DESC);
