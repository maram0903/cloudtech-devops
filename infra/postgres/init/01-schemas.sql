-- Exécuté une seule fois, à la création du volume PostgreSQL.
-- Une instance, une base, un schéma logique par microservice (cf. CDC §3.4).
-- Chaque service crée/migre ses propres tables dans SON schéma au démarrage
-- (migrations versionnées dans services/<service>/migrations, table schema_migrations).
CREATE SCHEMA IF NOT EXISTS auth;
CREATE SCHEMA IF NOT EXISTS admin;
CREATE SCHEMA IF NOT EXISTS employee;
CREATE SCHEMA IF NOT EXISTS project;
CREATE SCHEMA IF NOT EXISTS monitoring;
CREATE SCHEMA IF NOT EXISTS incident;
CREATE SCHEMA IF NOT EXISTS notification;
CREATE SCHEMA IF NOT EXISTS reporting;

COMMENT ON SCHEMA auth IS 'Auth Service — comptes, rôles, permissions';
COMMENT ON SCHEMA admin IS 'Administration Service — départements, paramètres, audit';
COMMENT ON SCHEMA employee IS 'Employee Service — employés, équipes, compétences';
COMMENT ON SCHEMA project IS 'Project Service — projets, tâches, affectations';
COMMENT ON SCHEMA monitoring IS 'Monitoring Service — services supervisés, mesures, alertes';
COMMENT ON SCHEMA incident IS 'Incident Service — incidents, commentaires, SLA';
COMMENT ON SCHEMA notification IS 'Notification Service — notifications, préférences';
COMMENT ON SCHEMA reporting IS 'Reporting Service — instantanés d''indicateurs';
