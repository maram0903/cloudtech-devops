-- Notification Service : notifications et préférences (schéma "notification")
CREATE TABLE IF NOT EXISTS notifications (
    id          BIGSERIAL PRIMARY KEY,
    user_id     INT          NOT NULL,
    category    VARCHAR(15)  NOT NULL CHECK (category IN ('incident', 'alert', 'task', 'system')),
    level       VARCHAR(10)  NOT NULL DEFAULT 'info' CHECK (level IN ('info', 'success', 'warning', 'critical')),
    title       VARCHAR(200) NOT NULL,
    message     TEXT         NOT NULL DEFAULT '',
    link        VARCHAR(200),
    is_read     BOOLEAN      NOT NULL DEFAULT FALSE,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
    read_at     TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS idx_notifications_user ON notifications(user_id, is_read, created_at DESC);

CREATE TABLE IF NOT EXISTS preferences (
    user_id        INT PRIMARY KEY,
    incident       BOOLEAN NOT NULL DEFAULT TRUE,
    alert          BOOLEAN NOT NULL DEFAULT TRUE,
    task           BOOLEAN NOT NULL DEFAULT TRUE,
    system         BOOLEAN NOT NULL DEFAULT TRUE,
    email_digest   BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
