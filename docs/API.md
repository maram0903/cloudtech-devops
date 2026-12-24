# Documentation des API REST

Chaque microservice expose sa documentation interactive **OpenAPI / Swagger** (FastAPI) :

| Service | Swagger UI (via la passerelle) | Spécification OpenAPI |
|---|---|---|
| Auth Service | http://localhost:3000/api/auth/docs | `/api/auth/openapi.json` |
| Administration Service | http://localhost:3000/api/admin/docs | `/api/admin/openapi.json` |
| Employee Service | http://localhost:3000/api/employee/docs | `/api/employee/openapi.json` |
| Project Service | http://localhost:3000/api/project/docs | `/api/project/openapi.json` |
| Monitoring Service | http://localhost:3000/api/monitoring/docs | `/api/monitoring/openapi.json` |
| Incident Service | http://localhost:3000/api/incident/docs | `/api/incident/openapi.json` |
| Notification Service | http://localhost:3000/api/notification/docs | `/api/notification/openapi.json` |
| Reporting Service | http://localhost:3000/api/reporting/docs | `/api/reporting/openapi.json` |

## Conventions communes

- **Format** : JSON en entrée et en sortie, dates ISO 8601 (UTC).
- **Authentification** : en-tête `Authorization: Bearer <JWT>` obtenu via `POST /api/auth/login`. Le jeton est validé localement par chaque service (signature HS256 + liste de révocation Redis).
- **Autorisation (RBAC)** : chaque route sensible déclare sa permission ; tout le reste est refusé (403).
- **Pagination** : `?page=1&size=20` (max 100) → `{items, total, page, size, pages}`.
- **Codes HTTP** : 200/201/204 succès · 400 règle métier · 401 non authentifié · 403 permission manquante · 404 introuvable · 409 conflit d'unicité · 422 validation · 503 dépendance indisponible.
- **Format d'erreur uniforme** (tous services, passerelle comprise) :

```json
{ "error": { "code": "VALIDATION_ERROR", "message": "Données invalides",
             "details": [{ "field": "email", "message": "value is not a valid email address" }] } }
```

- **Routes `/internal/*`** : appels interservices uniquement (en-tête `X-Internal-Token`), **bloquées par la passerelle** (404).
- **Santé** : `GET /health` sur chaque service (utilisé par les healthchecks Docker).

> Ce fichier est généré par `python scripts/gen_api_docs.py` à partir du code des routes.

## Auth Service — `/api/auth`

| Méthode | Route | Description | Permission |
|---|---|---|---|
| `POST` | `/login` | Connexion (émet un JWT et un refresh token) | public |
| `POST` | `/refresh` | Renouveler la session (rotation du refresh token) | public |
| `POST` | `/logout` | Déconnexion (révoque le JWT et, si fourni, le refresh token) | authentifié |
| `POST` | `/password/forgot` | Demander un lien de réinitialisation (réponse identique qu'un compte existe ou non) | public |
| `POST` | `/password/reset` | Définir un nouveau mot de passe avec le lien reçu | public |
| `GET` | `/me` | Profil de l'utilisateur connecté | authentifié |
| `GET` | `/users` | Lister les comptes (paginé) | `users:read` |
| `GET` | `/users/directory` | Annuaire minimal (pour les sélecteurs d'assignation) | authentifié |
| `POST` | `/users` | Créer un compte | `users:manage` |
| `GET` | `/users/{user_id}` | Consulter un compte | `users:read` |
| `PATCH` | `/users/{user_id}` | Modifier un compte (rôle, statut, mot de passe) | `users:manage` |
| `DELETE` | `/users/{user_id}` | Désactiver un compte | `users:manage` |
| `GET` | `/roles` | Lister les rôles et leurs permissions | `users:read` |
| `GET` | `/permissions` | Référentiel des permissions | `users:read` |
| `PUT` | `/roles/{role_id}/permissions` | Définir les permissions d'un rôle | `roles:manage` |
| `GET` | `/internal/users` | Liste des utilisateurs actifs par rôle (appel interservices) | interne (X-Internal-Token) |
| `GET` | `/internal/stats` | Statistiques agrégées (consommées par le Reporting Service) | interne (X-Internal-Token) |

## Administration Service — `/api/admin`

| Méthode | Route | Description | Permission |
|---|---|---|---|
| `GET` | `/departments` | Lister les départements | `departments:read` |
| `POST` | `/departments` | Créer un département | `departments:manage` |
| `GET` | `/departments/{dep_id}` | Consulter un département | `departments:read` |
| `PATCH` | `/departments/{dep_id}` | Modifier un département | `departments:manage` |
| `DELETE` | `/departments/{dep_id}` | Archiver un département | `departments:manage` |
| `GET` | `/settings` | Lister les paramètres généraux | `departments:read` |
| `PUT` | `/settings/{key}` | Modifier un paramètre | `settings:manage` |
| `GET` | `/audit` | Journal d'audit (paginé, filtrable) | `audit:read` |
| `POST` | `/internal/audit` | Enregistrer un événement d'audit (repli si Redis indisponible) | interne (X-Internal-Token) |
| `GET` | `/internal/departments/{dep_id}` | Vérifier un département (utilisé par l'Employee Service) | interne (X-Internal-Token) |
| `GET` | `/internal/settings/{key}` | Lire un paramètre (utilisé par le Monitoring Service) | interne (X-Internal-Token) |

## Employee Service — `/api/employee`

| Méthode | Route | Description | Permission |
|---|---|---|---|
| `GET` | `/employees` | Lister les employés (paginé, recherche, filtres) | `employees:read` |
| `GET` | `/employees/me` | Ma fiche employé | authentifié |
| `POST` | `/employees` | Créer une fiche employé | `employees:write` |
| `GET` | `/employees/{emp_id}` | Consulter une fiche employé | `employees:read` |
| `PATCH` | `/employees/{emp_id}` | Modifier une fiche employé | `employees:write` |
| `PUT` | `/employees/{emp_id}/skills` | Définir les compétences d'un employé | `employees:write` |
| `GET` | `/teams` | Lister les équipes | `employees:read` |
| `POST` | `/teams` | Créer une équipe | `employees:write` |
| `PATCH` | `/teams/{team_id}` | Modifier une équipe | `employees:write` |
| `GET` | `/skills` | Référentiel des compétences | `employees:read` |
| `POST` | `/skills` | Ajouter une compétence | `employees:write` |
| `GET` | `/internal/employees/{emp_id}` | Résoudre un employé (utilisé par le Project Service) | interne (X-Internal-Token) |
| `GET` | `/internal/stats` | Statistiques agrégées (consommées par le Reporting Service) | interne (X-Internal-Token) |

## Project Service — `/api/project`

| Méthode | Route | Description | Permission |
|---|---|---|---|
| `GET` | `/projects` | Lister les projets (paginé, filtres) | `projects:read` ou `tasks:update` |
| `POST` | `/projects` | Créer un projet | `projects:write` |
| `GET` | `/projects/{pid}` | Détail d'un projet avec tâches et membres | `projects:read` ou `tasks:update` |
| `PATCH` | `/projects/{pid}` | Modifier un projet | `projects:write` |
| `DELETE` | `/projects/{pid}` | Annuler un projet | `projects:write` |
| `POST` | `/projects/{pid}/members` | Affecter un employé au projet | `projects:write` |
| `DELETE` | `/projects/{pid}/members/{employee_id}` | Retirer un membre du projet | `projects:write` |
| `GET` | `/tasks` | Lister les tâches (filtres) | `projects:read` |
| `GET` | `/tasks/mine` | Mes tâches | authentifié |
| `POST` | `/projects/{pid}/tasks` | Créer une tâche dans un projet | `projects:write` |
| `PATCH` | `/tasks/{tid}` | Modifier une tâche (l'assigné ne peut changer que l'état) | `projects:write` ou `tasks:update` |
| `DELETE` | `/tasks/{tid}` | Supprimer une tâche | `projects:write` |
| `GET` | `/internal/stats` | Statistiques agrégées (consommées par le Reporting Service) | interne (X-Internal-Token) |

## Monitoring Service — `/api/monitoring`

| Méthode | Route | Description | Permission |
|---|---|---|---|
| `GET` | `/services` | Inventaire des services supervisés | `monitoring:read` |
| `POST` | `/services` | Ajouter un service supervisé | `monitoring:write` |
| `GET` | `/services/{sid}` | Consulter un service supervisé | `monitoring:read` |
| `PATCH` | `/services/{sid}` | Modifier les seuils d'un service | `monitoring:write` |
| `GET` | `/services/{sid}/metrics` | Historique des mesures d'un service | `monitoring:read` |
| `POST` | `/services/{sid}/metrics` | Injecter une mesure (déclenche l'évaluation des règles d'alerte) | `monitoring:write` |
| `POST` | `/services/{sid}/simulate` | Simuler un scénario (panne, latence, CPU, rétablissement) — démonstration A4 | `monitoring:write` |
| `GET` | `/alerts` | Lister les alertes (paginé) | `monitoring:read` |
| `PATCH` | `/alerts/{aid}` | Acquitter ou résoudre une alerte | `monitoring:write` |
| `GET` | `/internal/stats` | Statistiques agrégées (consommées par le Reporting Service) | interne (X-Internal-Token) |

## Incident Service — `/api/incident`

| Méthode | Route | Description | Permission |
|---|---|---|---|
| `GET` | `/incidents` | Lister les incidents (paginé, filtres) | `incidents:read` |
| `POST` | `/incidents` | Déclarer un incident | `incidents:write` |
| `GET` | `/incidents/{iid}` | Détail avec commentaires et SLA | `incidents:read` |
| `PATCH` | `/incidents/{iid}` | Modifier titre, description ou sévérité | `incidents:write` |
| `POST` | `/incidents/{iid}/status` | Changer l'état (cycle de vie contrôlé) | `incidents:write` |
| `POST` | `/incidents/{iid}/assign` | Assigner / prendre en charge | `incidents:assign` |
| `POST` | `/incidents/{iid}/comments` | Ajouter un commentaire | `incidents:write` |
| `GET` | `/sla-rules` | Lister les règles SLA | `incidents:read` |
| `PUT` | `/sla-rules/{severity}` | Modifier une règle SLA | `settings:manage` |
| `POST` | `/internal/incidents/from-alert` | Création d'incident depuis une alerte (idempotent) | interne (X-Internal-Token) |
| `GET` | `/internal/stats` | Statistiques agrégées (consommées par le Reporting Service) | interne (X-Internal-Token) |

## Notification Service — `/api/notification`

| Méthode | Route | Description | Permission |
|---|---|---|---|
| `GET` | `/notifications` | Mes notifications (paginé) | `notifications:read` |
| `GET` | `/notifications/unread-count` | Nombre de notifications non lues | `notifications:read` |
| `POST` | `/notifications/{nid}/read` | Marquer une notification comme lue | `notifications:read` |
| `POST` | `/notifications/read-all` | Tout marquer comme lu | `notifications:read` |
| `GET` | `/preferences` | Mes préférences de notification | `notifications:read` |
| `PUT` | `/preferences` | Enregistrer mes préférences | `notifications:read` |
| `POST` | `/broadcast` | Diffuser une annonce à un ou plusieurs rôles | `notifications:broadcast` |
| `POST` | `/internal/notifications` | Créer des notifications pour des utilisateurs ou des rôles | interne (X-Internal-Token) |
| `GET` | `/internal/stats` | Statistiques agrégées (consommées par le Reporting Service) | interne (X-Internal-Token) |

## Reporting Service — `/api/reporting`

| Méthode | Route | Description | Permission |
|---|---|---|---|
| `GET` | `/overview` | Indicateurs synthétiques du tableau de bord | authentifié |
| `GET` | `/history` | Historique journalier des indicateurs | `reports:read` |
| `GET` | `/export` | Exporter les indicateurs au format CSV | `reports:read` |
| `POST` | `/snapshots` | Forcer un instantané des indicateurs | `reports:read` |

## Exemples (curl)

```bash
# Connexion
TOKEN=$(curl -s -X POST http://localhost:3000/api/auth/login -H 'Content-Type: application/json' \
  -d '{"email":"admin@cloudtech360.demo","password":"CloudTech@2026"}' \
  | python3 -c 'import sys,json; print(json.load(sys.stdin)["access_token"])')

# Incidents ouverts (paginé)
curl -s -H "Authorization: Bearer $TOKEN" 'http://localhost:3000/api/incident/incidents?status=open,in_progress&size=5'

# Simuler une panne : alerte critique → incident automatique → notification des techniciens
curl -s -X POST -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"scenario":"outage"}' http://localhost:3000/api/monitoring/services/8/simulate

# Indicateurs consolidés
curl -s -H "Authorization: Bearer $TOKEN" http://localhost:3000/api/reporting/overview
```
