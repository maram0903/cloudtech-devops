-- Employee Service : employés, équipes, compétences (schéma "employee")
-- department_id référence un département de l'Administration Service : pas de clé
-- étrangère inter-schéma (propriété des données), la validation passe par l'API.
CREATE TABLE IF NOT EXISTS teams (
    id            SERIAL PRIMARY KEY,
    name          VARCHAR(100) NOT NULL UNIQUE,
    description   TEXT         NOT NULL DEFAULT '',
    department_id INT,
    lead_employee_id INT,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS employees (
    id            SERIAL PRIMARY KEY,
    user_id       INT UNIQUE,
    first_name    VARCHAR(60)  NOT NULL,
    last_name     VARCHAR(60)  NOT NULL,
    email         VARCHAR(160) NOT NULL UNIQUE,
    phone         VARCHAR(30),
    job_title     VARCHAR(100) NOT NULL,
    department_id INT,
    team_id       INT REFERENCES teams(id) ON DELETE SET NULL,
    hire_date     DATE,
    status        VARCHAR(20)  NOT NULL DEFAULT 'active'
                  CHECK (status IN ('active', 'on_leave', 'inactive')),
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ  NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_employees_department ON employees(department_id);
CREATE INDEX IF NOT EXISTS idx_employees_team ON employees(team_id);
CREATE INDEX IF NOT EXISTS idx_employees_name ON employees(lower(last_name), lower(first_name));

ALTER TABLE teams DROP CONSTRAINT IF EXISTS teams_lead_fk;
ALTER TABLE teams ADD CONSTRAINT teams_lead_fk FOREIGN KEY (lead_employee_id) REFERENCES employees(id) ON DELETE SET NULL;

CREATE TABLE IF NOT EXISTS skills (
    id       SERIAL PRIMARY KEY,
    name     VARCHAR(60) NOT NULL UNIQUE,
    category VARCHAR(40) NOT NULL DEFAULT 'technique'
);

CREATE TABLE IF NOT EXISTS employee_skills (
    employee_id INT NOT NULL REFERENCES employees(id) ON DELETE CASCADE,
    skill_id    INT NOT NULL REFERENCES skills(id) ON DELETE CASCADE,
    level       SMALLINT NOT NULL CHECK (level BETWEEN 1 AND 5),
    PRIMARY KEY (employee_id, skill_id)
);
