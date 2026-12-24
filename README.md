# CloudTech 360

**Plateforme d'administration et de supervision IT** — étapes 1 (développement fonctionnel) et 2 (dockerisation)
du cahier des charges.

- Frontend **React 18 + TypeScript** (Vite), responsive, thème bleu nuit / turquoise
- **8 microservices FastAPI** (Python 3.12) aux responsabilités distinctes, API REST documentées (Swagger)
- **PostgreSQL 16** (un schéma par service, migrations versionnées) et **Redis 7** (événements, cache, révocation JWT)
- **Dapr 1.19** : un sidecar par microservice (invocation de service, Pub/Sub, state store, résilience)
- Authentification **JWT** + **RBAC** vérifié côté backend
- **Docker Compose** : toute la plateforme démarre avec une seule commande

---

## Démarrage rapide

Prérequis : Docker Engine 24+ et Docker Compose v2.

```bash
# 1. Configuration (génère .env avec des secrets aléatoires)
make env                      # ou : cp .env.example .env  puis éditer les valeurs « change-me »

# 2. Construction et démarrage de toute la plateforme
docker compose up --build -d

# 3. Ouvrir l'application
#    http://localhost:3000
```

Le premier démarrage prend 2 à 4 minutes (construction des images). Les conteneurs deviennent `healthy` dans
l'ordre : PostgreSQL et Redis, puis les 8 microservices et leurs sidecars Dapr, puis le frontend.

> **Mise à jour d'une installation existante** : relancer `make env`. Il ajoute à `.env` les jetons Dapr manquants
> (`DAPR_API_TOKEN`, `APP_API_TOKEN`) sans toucher aux autres valeurs.

### Comptes de démonstration (données fictives)

Mot de passe commun : **`CloudTech@2026`** (variable `DEMO_PASSWORD`)

| Rôle | E-mail | Ce qu'il peut faire |
|---|---|---|
| Administrateur | `admin@cloudtech360.demo` | Tout : comptes, rôles, départements, paramètres, SLA, audit |
| Manager | `manager@cloudtech360.demo` | Équipes, employés, projets, tâches, affectations, indicateurs |
| Technicien IT | `tech@cloudtech360.demo` · `tech2@cloudtech360.demo` | Supervision, alertes, prise en charge et suivi des incidents |
| Employé | `employee@cloudtech360.demo` · `mehdi@cloudtech360.demo` | Profil, tâches assignées, projets affectés, notifications |

Sur l'écran de connexion, un clic sur une carte « compte de démonstration » remplit le formulaire.

---

## Commandes

| Action | Commande | Raccourci |
|---|---|---|
| Construire et démarrer | `docker compose up --build -d` | `make up` |
| État et santé des conteneurs | `docker compose ps` | `make ps` |
| Logs de tous les services | `docker compose logs -f --tail=100` | `make logs` |
| Logs d'un service | `docker compose logs -f incident-service` | `make logs-incident` |
| Logs des sidecars Dapr | `docker compose logs -f incident-service-dapr` | `make logs-dapr` (les 8) |
| Arrêter (conteneurs conservés) | `docker compose stop` | `make stop` |
| Arrêter et supprimer les conteneurs | `docker compose down` | `make down` |
| Redémarrer | `docker compose restart` | `make restart` |
| Reconstruire un seul service | `docker compose up --build -d project-service` | — |
| Nettoyer (images locales, réseau) | `docker compose down --rmi local --remove-orphans` | `make clean` |
| **⚠ Supprimer les données** | `docker compose down -v` | `make reset-data` (demande confirmation) |
| Publier BDD/Redis/services en local | `docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d` | `make up-dev` |

> `down`, `stop` et `clean` **conservent** les volumes `cloudtech360_pgdata` et `cloudtech360_redisdata`.
> Seul `down -v` (ou `make reset-data`, avec confirmation explicite) efface les données.

---

## Architecture

```
cloudtech360/
├── docker-compose.yml          # stack complète : frontend + 8 services et leurs sidecars Dapr + PostgreSQL + Redis
├── docker-compose.dev.yml      # surcharge : publie BDD, Redis et services sur 127.0.0.1
├── .env.example                # variables d'environnement (sans secret réel)
├── Makefile                    # raccourcis
├── frontend/                   # React + TypeScript (Vite) — servi par Nginx, qui fait aussi passerelle /api
│   ├── Dockerfile              # build Node → image nginx-unprivileged
│   ├── nginx/default.conf      # SPA + reverse proxy /api/<service>/ → <service>-service:8000
│   └── src/
│       ├── api/                # couche de services HTTP centralisée (http.ts + un module par microservice)
│       ├── auth/               # contexte d'authentification, routes protégées par permission
│       ├── components/         # UI (boutons, cartes, modales, tableaux…), layout, graphiques
│       ├── hooks/              # chargement de données, debounce
│       ├── pages/              # un dossier par espace : admin, employees, projects, monitoring, incidents…
│       ├── styles/             # design tokens, base, composants, layout
│       ├── types/              # types TypeScript des contrats d'API
│       └── utils/              # formatage (dates FR, durées), libellés métier
├── services/
│   ├── common/                 # bibliothèque partagée cloudtech_common (config, sécurité, erreurs, BDD, événements…)
│   ├── auth/                   # chaque service : Dockerfile, app/, migrations/, tests/, requirements.txt
│   ├── admin/
│   ├── employee/
│   ├── project/
│   ├── monitoring/
│   ├── incident/
│   ├── notification/
│   └── reporting/
├── infra/
│   ├── dapr/                   # composants Dapr (Pub/Sub, état), résilience et configuration des sidecars
│   ├── postgres/init/          # création des schémas au premier démarrage du volume
│   └── redis/redis.conf        # persistance AOF, mémoire maximale
├── scripts/                    # tests unitaires, tests d'acceptation E2E, génération de doc, mode dev local
└── docs/
    ├── ARCHITECTURE.md         # découpage, données, sécurité, fiabilité, diagrammes
    ├── API.md                  # tous les endpoints avec leur permission
    └── EVENTS.md               # contrats et garanties de livraison des événements
```

Détails : [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) · [docs/API.md](docs/API.md) · [docs/EVENTS.md](docs/EVENTS.md)

### Services, ports, volumes

| Conteneur | Image | Port interne | Publié sur l'hôte | Volume | Dépend de (santé) |
|---|---|---|---|---|---|
| `frontend` | `cloudtech360/frontend` | 8080 | **3000** | — | les 8 services |
| `auth-service` | `cloudtech360/auth-service` | 8000 | non (8001 en dev) | — | postgres, redis |
| `admin-service` | `cloudtech360/admin-service` | 8000 | non (8002 en dev) | — | postgres, redis |
| `employee-service` | `cloudtech360/employee-service` | 8000 | non (8003 en dev) | — | postgres, redis |
| `project-service` | `cloudtech360/project-service` | 8000 | non (8004 en dev) | — | postgres, redis |
| `monitoring-service` | `cloudtech360/monitoring-service` | 8000 | non (8005 en dev) | — | postgres, redis |
| `incident-service` | `cloudtech360/incident-service` | 8000 | non (8006 en dev) | — | postgres, redis |
| `notification-service` | `cloudtech360/notification-service` | 8000 | non (8007 en dev) | — | postgres, redis |
| `reporting-service` | `cloudtech360/reporting-service` | 8000 | non (8008 en dev) | — | postgres, redis |
| `<service>-dapr` (× 8) | `daprio/daprd:1.19.3` | 3500, 50002, 9090 | non | — | redis, son service |
| `postgres` | `postgres:16.6-alpine` | 5432 | non (5432 en dev) | `cloudtech360_pgdata` | — |
| `redis` | `redis:7.4.1-alpine` | 6379 | non (6379 en dev) | `cloudtech360_redisdata` | — |

Réseau : `cloudtech-net` (bridge). Les conteneurs se joignent par nom de service (`http://auth-service:8000`).

### Passerelle et documentation des API

Le conteneur `frontend` route `/api/<service>/…` vers le microservice correspondant ; les routes
`/api/<service>/internal/…` sont bloquées. Swagger de chaque service :

`http://localhost:3000/api/auth/docs` · `/api/admin/docs` · `/api/employee/docs` · `/api/project/docs` ·
`/api/monitoring/docs` · `/api/incident/docs` · `/api/notification/docs` · `/api/reporting/docs`

### Variables d'environnement

| Variable | Rôle | Défaut |
|---|---|---|
| `POSTGRES_DB`, `POSTGRES_USER` | Base et utilisateur PostgreSQL | `cloudtech` |
| `POSTGRES_PASSWORD` | Mot de passe PostgreSQL | **obligatoire** |
| `JWT_SECRET` | Secret de signature des JWT (partagé par les services) | **obligatoire** |
| `JWT_EXPIRES_MINUTES` | Durée de validité d'une session | `120` |
| `INTERNAL_API_KEY` | Jeton des appels interservices `/internal/*` | **obligatoire** |
| `DAPR_API_TOKEN` | Jeton exigé par les sidecars Dapr | **obligatoire** |
| `APP_API_TOKEN` | Jeton des sidecars vers les services (`/dapr/*`) | **obligatoire** |
| `HTTP_TIMEOUT_SECONDS`, `HTTP_RETRIES` | Délai et tentatives des appels interservices | `3`, `2` |
| `SEED_DEMO_DATA`, `DEMO_PASSWORD` | Données fictives de démonstration | `true`, `CloudTech@2026` |
| `SIMULATOR_INTERVAL_SECONDS` | Fréquence du simulateur de mesures (0 = désactivé) | `30` |
| `SNAPSHOT_INTERVAL_SECONDS` | Fréquence des instantanés d'indicateurs | `600` |
| `FRONTEND_PORT` | Port publié sur l'hôte | `3000` |
| `LOG_LEVEL` | Niveau des logs JSON | `INFO` |

Docker Compose refuse de démarrer si une variable obligatoire manque.

---

## Parcours fonctionnels

| Espace | Ce que l'on y fait |
|---|---|
| **Tableau de bord** | Disponibilité, incidents ouverts, projets actifs, SLA, tendances, alertes et tâches en cours |
| **Mon espace** | Profil, compétences, droits, tâches assignées (changement d'état), projets affectés |
| **Administration** | Comptes (création, rôle, désactivation), matrice rôles × permissions, départements, paramètres, règles SLA, annonces, journal d'audit filtrable |
| **Employés** | Liste paginée avec recherche et filtres, fiche détaillée, compétences (niveaux 1–5), équipes |
| **Projets** | Cartes avec avancement, détail en kanban (À faire → Terminée), tâches, affectations de membres |
| **Supervision** | Services supervisés en temps réel, courbes latence/CPU/mémoire, alertes (acquitter, résoudre), **simulation de pannes** |
| **Incidents** | Liste filtrable, déclaration, prise en charge/assignation, commentaires, cycle de vie contrôlé, compte à rebours SLA |
| **Notifications** | Centre de notifications, lu/non lu, préférences par catégorie |
| **Rapports** | MTTR, MTTA, respect des SLA, disponibilité, répartitions, historique des indicateurs |

### Démonstration du scénario du cahier des charges (A4)

1. Se connecter en **technicien** (`tech@cloudtech360.demo`).
2. **Supervision** → cliquer sur un service → **Panne totale**.
3. Le Monitoring Service enregistre une alerte critique et appelle l'Incident Service : un toast annonce l'incident
   `INC-10xx` ouvert automatiquement.
4. La cloche de notifications des techniciens s'incrémente (événement Dapr → Notification Service).
5. **Incidents** → ouvrir l'incident → **Prendre en charge**, commenter, **Résoudre** (note obligatoire), **Clôturer**.
6. **Rapports** : MTTR, SLA et tendance sont mis à jour.
7. Revenir sur le service → **Rétablissement** : l'alerte est résolue automatiquement.

---

## Tests

### Tests unitaires (sans base de données)

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e services/common bcrypt pytest
make test                    # ou ./scripts/run_unit_tests.sh
```

101 tests : intégration Dapr (invocation, publication, réception, jetons), hachage et politique des mots de passe, JWT (signature, expiration, falsification), cohérence RBAC,
règles de tâches (assigné vs gestionnaire), avancement, règles d'alerte, correspondance alerte → incident,
transitions d'état et calcul SLA, distribution des notifications, agrégation partielle du reporting, validations.

### Tests d'acceptation de bout en bout (stack démarrée)

```bash
pip install httpx
make e2e                     # ou : python3 scripts/e2e_acceptance.py
```

30 vérifications couvrant les critères **A1 à A5** du cahier des charges, à travers la passerelle :

| ID | Vérifié |
|---|---|
| A1 | JWT délivré / 401 sur identifiants invalides / 401 sans jeton / révocation à la déconnexion |
| A2 | Autorisations backend : 403 pour employé (comptes), manager (départements), technicien (audit) |
| A3 | Création + relecture employé, projet, affectation, tâche ; 422 au format uniforme ; droits de l'assigné |
| A4 | Panne simulée → alerte critique → incident (sévérité, statut, source) → prise en charge → commentaire → transition interdite refusée → résolution |
| A5 | Notifications reçues (technicien, employé) ; indicateurs cohérents ; audit alimenté par plusieurs services |

### Critères Docker (D1–D5)

| ID | Comment le vérifier |
|---|---|
| D1 | `docker compose build` — chaque image se construit indépendamment |
| D2 | `docker compose up -d` puis `docker compose ps` — tous les conteneurs `healthy` |
| D3 | `make e2e` — les appels Project→Employee, Monitoring→Incident, Notification→Auth… passent par le DNS Docker |
| D4 | `docker compose restart postgres` puis `docker compose down && docker compose up -d` — les données sont toujours là |
| D5 | `docker compose logs -f <service>` (logs JSON structurés) puis `docker compose stop` |

---

## Développement sans Docker (étape 1)

```bash
# PostgreSQL + Redis (au choix : installés localement, ou via Docker)
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d postgres redis

# Backend : 8 services sur les ports 8001–8008, rechargement automatique (sans Dapr : DAPR_ENABLED=false par défaut)
python3 -m venv .venv && . .venv/bin/activate
pip install -e services/common bcrypt
./scripts/dev_local.sh

# Frontend : Vite proxifie /api/<service> vers localhost:800x
cd frontend && npm install && npm run dev      # → http://localhost:5173
```

### Ajouter une migration

Créer `services/<service>/migrations/002_description.sql` : elle est appliquée automatiquement au prochain
démarrage du service, une seule fois (suivi dans `<schéma>.schema_migrations`).

---

## Hors périmètre (phases ultérieures)

Grafana et DevSecOps approfondi. Les données de supervision sont
simulées ou injectées via l'API `POST /api/monitoring/services/{id}/metrics` (cf. CDC §9).

## Intégration continue, sécurité et déploiement

- **CI GitHub Actions** (`.github/workflows/ci.yml`) : tests unitaires des 8 services, typage et build du frontend,
  Hadolint sur les Dockerfiles, Gitleaks sur tout l'historique, Semgrep (SAST), build des images, scan Trivy
  bloquant sur les vulnérabilités CRITICAL corrigeables, tests d'acceptation E2E, publication GHCR sur `main`.
- **Dependabot** (`.github/dependabot.yml`) : mises à jour hebdomadaires des dépendances et des images.
- **Kubernetes** (`k8s/`) : manifests de base Kustomize, voir `k8s/README.md`.
- **Jenkins** (`Jenkinsfile`) : déploiement sur le cluster avec vérification de santé et retour arrière en cas d'échec.
- **Supervision** : `docker compose --profile observability up -d` lance Prometheus sur `http://localhost:9090`.
