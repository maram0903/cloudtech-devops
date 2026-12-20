-- Project Service : projets, tâches, affectations (schéma "project")
CREATE TABLE IF NOT EXISTS projects (
    id            SERIAL PRIMARY KEY,
    code          VARCHAR(16)  NOT NULL UNIQUE,
    name          VARCHAR(120) NOT NULL,
    description   TEXT         NOT NULL DEFAULT '',
    status        VARCHAR(20)  NOT NULL DEFAULT 'planned'
                  CHECK (status IN ('planned', 'active', 'on_hold', 'completed', 'cancelled')),
    priority      VARCHAR(10)  NOT NULL DEFAULT 'medium'
                  CHECK (priority IN ('low', 'medium', 'high', 'critical')),
    start_date    DATE,
    due_date      DATE,
    department_id INT,
    owner_user_id INT,
    owner_name    VARCHAR(120),
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    CONSTRAINT projects_dates CHECK (due_date IS NULL OR start_date IS NULL OR due_date >= start_date)
);
CREATE INDEX IF NOT EXISTS idx_projects_status ON projects(status);

-- Affectations : membres d'un projet (référence vers Employee Service par identifiant)
CREATE TABLE IF NOT EXISTS project_members (
    project_id   INT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    employee_id  INT NOT NULL,
    user_id      INT,
    member_name  VARCHAR(120) NOT NULL,
    role         VARCHAR(60)  NOT NULL DEFAULT 'Contributeur',
    allocation   SMALLINT     NOT NULL DEFAULT 100 CHECK (allocation BETWEEN 5 AND 100),
    assigned_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
    PRIMARY KEY (project_id, employee_id)
);
CREATE INDEX IF NOT EXISTS idx_members_user ON project_members(user_id);

CREATE TABLE IF NOT EXISTS tasks (
    id                   SERIAL PRIMARY KEY,
    project_id           INT          NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    title                VARCHAR(160) NOT NULL,
    description          TEXT         NOT NULL DEFAULT '',
    status               VARCHAR(20)  NOT NULL DEFAULT 'todo'
                         CHECK (status IN ('todo', 'in_progress', 'review', 'done')),
    priority             VARCHAR(10)  NOT NULL DEFAULT 'medium'
                         CHECK (priority IN ('low', 'medium', 'high', 'critical')),
    due_date             DATE,
    estimate_hours       NUMERIC(6,1),
    assignee_employee_id INT,
    assignee_user_id     INT,
    assignee_name        VARCHAR(120),
    created_at           TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at           TIMESTAMPTZ  NOT NULL DEFAULT now(),
    completed_at         TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS idx_tasks_project ON tasks(project_id, status);
CREATE INDEX IF NOT EXISTS idx_tasks_assignee ON tasks(assignee_user_id);
