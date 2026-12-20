-- Monitoring Service : services supervisés, mesures, alertes (schéma "monitoring")
CREATE TABLE IF NOT EXISTS monitored_services (
    id                   SERIAL PRIMARY KEY,
    name                 VARCHAR(80)  NOT NULL UNIQUE,
    type                 VARCHAR(20)  NOT NULL CHECK (type IN ('api', 'web', 'database', 'cache', 'network', 'storage', 'queue')),
    endpoint             VARCHAR(200) NOT NULL,
    environment          VARCHAR(20)  NOT NULL DEFAULT 'production'
                         CHECK (environment IN ('production', 'staging', 'development')),
    owner_team           VARCHAR(80),
    status               VARCHAR(12)  NOT NULL DEFAULT 'unknown' CHECK (status IN ('up', 'degraded', 'down', 'unknown')),
    cpu_threshold        SMALLINT     NOT NULL DEFAULT 85 CHECK (cpu_threshold BETWEEN 10 AND 100),
    memory_threshold     SMALLINT     NOT NULL DEFAULT 90 CHECK (memory_threshold BETWEEN 10 AND 100),
    latency_threshold_ms INT          NOT NULL DEFAULT 800 CHECK (latency_threshold_ms > 0),
    is_active            BOOLEAN      NOT NULL DEFAULT TRUE,
    last_check_at        TIMESTAMPTZ,
    created_at           TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS metrics (
    id              BIGSERIAL PRIMARY KEY,
    service_id      INT         NOT NULL REFERENCES monitored_services(id) ON DELETE CASCADE,
    ts              TIMESTAMPTZ NOT NULL DEFAULT now(),
    cpu_percent     NUMERIC(5,2) CHECK (cpu_percent BETWEEN 0 AND 100),
    memory_percent  NUMERIC(5,2) CHECK (memory_percent BETWEEN 0 AND 100),
    latency_ms      INT CHECK (latency_ms >= 0),
    available       BOOLEAN     NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_metrics_service_ts ON metrics(service_id, ts DESC);

CREATE TABLE IF NOT EXISTS alerts (
    id           SERIAL PRIMARY KEY,
    service_id   INT          NOT NULL REFERENCES monitored_services(id) ON DELETE CASCADE,
    type         VARCHAR(30)  NOT NULL,
    severity     VARCHAR(10)  NOT NULL CHECK (severity IN ('info', 'warning', 'critical')),
    message      TEXT         NOT NULL,
    status       VARCHAR(15)  NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'acknowledged', 'resolved')),
    value        NUMERIC(10,2),
    incident_id  INT,
    incident_ref VARCHAR(20),
    created_at   TIMESTAMPTZ  NOT NULL DEFAULT now(),
    acknowledged_at TIMESTAMPTZ,
    resolved_at  TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS idx_alerts_status ON alerts(status, created_at DESC);
-- Une seule alerte ouverte par service et par type (pas de doublon pendant une panne)
CREATE UNIQUE INDEX IF NOT EXISTS uq_alerts_open ON alerts(service_id, type) WHERE status <> 'resolved';
