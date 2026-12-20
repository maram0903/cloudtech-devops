-- Reporting Service : instantanés d'indicateurs pour les tendances (schéma "reporting")
CREATE TABLE IF NOT EXISTS kpi_snapshots (
    id      BIGSERIAL PRIMARY KEY,
    ts      TIMESTAMPTZ NOT NULL DEFAULT now(),
    payload JSONB       NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_snapshots_ts ON kpi_snapshots(ts DESC);

-- Vue de reporting : un point par jour (dernier instantané de la journée)
CREATE OR REPLACE VIEW daily_kpis AS
SELECT DISTINCT ON (ts::date) ts::date AS day, payload
FROM kpi_snapshots
ORDER BY ts::date, ts DESC;
