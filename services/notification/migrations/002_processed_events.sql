-- Idempotence des consommateurs : eventId déjà traités (purge après 7 jours au démarrage)
CREATE TABLE IF NOT EXISTS processed_events (
    event_id     UUID         PRIMARY KEY,
    event_type   VARCHAR(60)  NOT NULL,
    processed_at TIMESTAMPTZ  NOT NULL DEFAULT now()
);
