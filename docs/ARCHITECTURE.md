# Architecture de CloudTech 360

## Vue d'ensemble

```mermaid
flowchart LR
    U[Navigateur] -->|HTTP :3000| F["frontend (Nginx)<br/>SPA React + passerelle /api"]
    F -->|/api/auth| A[auth-service]
    F -->|/api/admin| AD[admin-service]
    F -->|/api/employee| E[employee-service]
    F -->|/api/project| P[project-service]
    F -->|/api/monitoring| M[monitoring-service]
    F -->|/api/incident| I[incident-service]
    F -->|/api/notification| N[notification-service]
    F -->|/api/reporting| R[reporting-service]

    E -.REST interne.-> AD
    P -.REST interne.-> E
    M -.REST interne.-> I
    M -.REST interne.-> AD
    I -.REST interne.-> A
    N -.REST interne.-> A
    R -.REST interne /internal/stats.-> A & E & P & M & I & N

    A & AD & E & P & M & I & N & R --> PG[(PostgreSQL<br/>1 schéma par service)]
    A & AD & E & P & M & I & N & R <--> RD[(Redis<br/>événements · cache · révocation)]
```

Les flèches pointillées et les accès Pub/Sub et cache passent par les **sidecars Dapr** (voir ci-dessous).

Tous les conteneurs partagent le réseau Docker privé `cloudtech-net` et se joignent par **nom de service**
(`http://incident-service:8000`). Seul le conteneur `frontend` publie un port sur l'hôte (3000).

## Dapr

Chaque microservice a son sidecar Dapr : un conteneur `<service>-dapr` dans Docker Compose, un conteneur injecté dans
le pod sur Kubernetes. L'application lui parle en HTTP, sans SDK (`cloudtech_common/dapr.py`).

```mermaid
flowchart LR
    M[monitoring-service] -->|invoke incident-service| MD[sidecar monitoring]
    MD -->|gRPC :50002| ID[sidecar incident]
    ID --> I[incident-service]
    I -->|publish| ID
    ID --> R[(Redis Streams)]
    R --> ND[sidecar notification]
    ND -->|POST /dapr/events| N[notification-service]
```

| Brique Dapr | Remplace | Ressource |
|---|---|---|
| Invocation de service | appels HTTP directs `http://incident-service:8000` | app-id = `<service>-service` |
| Pub/Sub | Redis Pub/Sub (messages perdus si le consommateur est arrêté) | `cloudtech-pubsub` (`pubsub.redis`) |
| State store | cache du reporting, marqueurs du simulateur | `cloudtech-state` (`state.redis`) |
| Resiliency | reprises codées dans l'application | `cloudtech-resiliency` |

Choix à connaître :

- **La révocation des JWT reste en accès Redis direct** : elle est lue à chaque requête, par tous les services, alors
  qu'un state store Dapr est privé à chaque application.
- **Les sondes du Monitoring Service restent directes** : elles doivent mesurer le service, pas le sidecar.
- **La passerelle Nginx n'a pas de sidecar** ; elle bloque `/internal/*` et `/dapr/*`.
- **Pas de disjoncteur** : celui de Dapr compte aussi les 4xx ; cinq identifiants inexistants couperaient un service sain.
- **Jetons** : `DAPR_API_TOKEN` (application → sidecar) et `APP_API_TOKEN` (sidecar → application, exigé sur `/dapr/*`).
- **mTLS** entre sidecars sur Kubernetes ; pas dans Docker Compose, où le trafic reste sur le réseau privé.
- **`DAPR_ENABLED=false`** revient aux appels directs et à Redis Pub/Sub (développement sans Docker).

## Découpage en microservices

| Service | Responsabilité | Schéma PostgreSQL | Dépendances synchrones |
|---|---|---|---|
| **auth** | Connexion/déconnexion, JWT, comptes, rôles, permissions | `auth` | — |
| **admin** | Départements, paramètres, journal d'audit centralisé | `admin` | — (consomme `audit` sur Redis) |
| **employee** | Fiches employés, équipes, compétences | `employee` | admin (validation département) |
| **project** | Projets, tâches, priorités, échéances, affectations | `project` | employee (résolution employé) |
| **monitoring** | Services supervisés, mesures, règles d'alerte, simulateur | `monitoring` | incident (escalade), admin (paramètre simulateur) |
| **incident** | Incidents, sévérité, assignation, commentaires, cycle de vie, SLA | `incident` | auth (annuaire techniciens) |
| **notification** | Notifications, statut de lecture, préférences | `notification` | auth (destinataires par rôle) |
| **reporting** | Agrégation et historique des indicateurs | `reporting` | tous (`/internal/stats`) |

Chaque service suit la même structure :

```
services/<service>/
├── Dockerfile            # image indépendante (python:3.12 slim, utilisateur non root, healthcheck)
├── requirements.txt      # dépendances propres au service (en plus de cloudtech-common)
├── migrations/           # migrations SQL versionnées (001_init.sql, 002_…)
├── app/
│   ├── main.py           # création de l'application, seed de démonstration, abonnements
│   ├── routes.py         # endpoints REST (permissions déclarées route par route)
│   ├── schemas.py        # modèles Pydantic (validation des entrées)
│   └── logic.py|rules.py # règles métier pures (testées unitairement)
└── tests/                # tests unitaires pytest
```

La bibliothèque partagée `services/common` (paquet `cloudtech_common`) ne contient **que** des briques
transverses : configuration par variables d'environnement, logs JSON, format d'erreur, pool PostgreSQL +
moteur de migrations, client HTTP interservices et bus d'événements (via Dapr), sécurité JWT/RBAC, pagination.

## Propriété des données

- Une instance PostgreSQL, **un schéma par service** (`search_path` du pool limité à ce schéma).
- Aucune clé étrangère entre schémas : un `department_id` dans `employee` est validé via l'API de
  l'Administration Service, jamais par lecture de ses tables.
- Les noms utiles à l'affichage (ex. `assignee_name`) sont **dénormalisés** au moment de l'affectation, ce qui
  évite des appels en cascade à la lecture.
- Migrations : `services/<service>/migrations/NNN_*.sql`, appliquées au démarrage dans l'ordre, une seule fois,
  tracées dans `<schéma>.schema_migrations`, sous verrou consultatif (`pg_advisory_xact_lock`) pour supporter
  plusieurs réplicas.

## Sécurité

| Mesure | Mise en œuvre |
|---|---|
| Mots de passe | bcrypt (coût 12), politique : 8+ caractères, majuscule, minuscule, chiffre |
| Anti-bruteforce | 5 échecs en 10 min → connexion refusée temporairement (table `login_attempts`) |
| JWT | HS256, `exp`, `jti`, `iss`, rôle et permissions embarqués ; validé localement par chaque service |
| Déconnexion | `jti` ajouté à la liste de révocation Redis (TTL = durée de vie restante) |
| RBAC | `require("perm")` sur chaque route sensible, **côté backend** ; refus par défaut |
| Appels internes | routes `/internal/*` protégées par `X-Internal-Token` et **bloquées par la passerelle** |
| Secrets | uniquement via `.env` (non versionné) ; `.env.example` sans secret réel ; aucun secret dans les images |
| Conteneurs | utilisateur non privilégié (uid 10001 / nginx-unprivileged), images officielles versionnées |
| Exposition | seul le port 3000 est publié ; PostgreSQL et Redis restent sur le réseau privé |
| En-têtes | `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy` sur la passerelle |

### Matrice des rôles (par défaut)

| Permission | Admin | Manager | Technicien | Employé |
|---|:-:|:-:|:-:|:-:|
| users:read | ✔ | ✔ | | |
| users:manage, roles:manage | ✔ | | | |
| departments:read | ✔ | ✔ | ✔ | ✔ |
| departments:manage, settings:manage, audit:read | ✔ | | | |
| employees:read | ✔ | ✔ | ✔ | |
| employees:write | ✔ | ✔ | | |
| projects:read | ✔ | ✔ | ✔ | |
| projects:write | ✔ | ✔ | | |
| tasks:update (ses propres tâches) | ✔ | ✔ | ✔ | ✔ |
| monitoring:read | ✔ | ✔ | ✔ | |
| monitoring:write | ✔ | | ✔ | |
| incidents:read | ✔ | ✔ | ✔ | |
| incidents:write, incidents:assign | ✔ | | ✔ | |
| notifications:read | ✔ | ✔ | ✔ | ✔ |
| notifications:broadcast | ✔ | | | |
| reports:read | ✔ | ✔ | ✔ | |

Les permissions des rôles non administrateurs sont modifiables depuis l'interface (Administration → Rôles).

## Fiabilité de la communication interservices

- **Délais d'attente** : 3 s par défaut (`HTTP_TIMEOUT_SECONDS`), 2,5 s pour le reporting.
- **Tentatives** : 2 reprises sur erreurs réseau/5xx, faites par le sidecar (`resiliency.yaml`) ; jamais sur 4xx.
- **Événements** : livrés au moins une fois, voir [EVENTS.md](EVENTS.md).
- **Indisponibilité** : l'erreur est convertie en `503 DEPENDENCY_UNAVAILABLE` au format uniforme.
- **Dégradation gracieuse** :
  - le Reporting affiche les indicateurs disponibles et signale les sources manquantes ;
  - si l'Incident Service est indisponible, l'alerte critique reste ouverte et l'escalade est **rejouée**
    périodiquement par le Monitoring Service ;
  - la création d'incident depuis une alerte est **idempotente** (`alert_id` unique).
- **Démarrage** : healthchecks Docker + `depends_on: condition: service_healthy` ; chaque service réessaie
  en plus sa connexion PostgreSQL (30 tentatives) et ses abonnements Redis se reconnectent automatiquement.

## Scénario de bout en bout (CDC §3.3)

```mermaid
sequenceDiagram
    participant M as Monitoring
    participant I as Incident
    participant R as Dapr Pub/Sub (Redis)
    participant N as Notification
    participant A as Auth
    participant Rep as Reporting
    M->>M: mesure « indisponible » → alerte SERVICE_DOWN (critique)
    M->>I: POST /internal/incidents/from-alert (timeout 3 s, retry)
    I-->>M: { id, reference: INC-10xx }
    I->>R: publish incident.created
    M->>R: publish alert.created
    R-->>N: incident.created / alert.created
    N->>A: GET /internal/users?role=technician
    N->>N: notifications pour chaque technicien (selon préférences)
    Rep->>I: GET /internal/stats (à la demande, cache 20 s)
```
