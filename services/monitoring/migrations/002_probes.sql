-- Monitoring Service : sondes réelles.
-- probe_url renseigné = service interrogé réellement (GET probe_url toutes les N secondes).
-- probe_url NULL = service simulé (données de démonstration).
ALTER TABLE monitored_services ADD COLUMN IF NOT EXISTS probe_url VARCHAR(200);
