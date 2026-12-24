<div align="center">

# CloudTech 360

**Plateforme d'administration et de supervision IT, en architecture microservices**

[![CI](https://github.com/maram0903/cloudtech-devops/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/maram0903/cloudtech-devops/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-8_microservices-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React_18-TypeScript-61DAFB?logo=react&logoColor=black)
![Dapr](https://img.shields.io/badge/Dapr-1.19-0D2192?logo=dapr&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![Kubernetes](https://img.shields.io/badge/Kubernetes-Kustomize-326CE5?logo=kubernetes&logoColor=white)

![Tableau de bord](docs/images/tableau-de-bord.png)

</div>

CloudTech 360 réunit dans une seule interface la gestion des équipes et des projets, la supervision des services et le
suivi des incidents. Quand un service tombe en panne, la plateforme le détecte, ouvre un incident, prévient les
techniciens et met à jour les indicateurs, sans intervention humaine.

## Sommaire

[Réalisations](#réalisations) · [Démarrage](#démarrage-rapide) · [Démonstration](#démonstration-en-5-minutes) ·
[Architecture](#architecture) · [Dapr](#dapr) · [Tests](#tests) · [CI/CD](#cicd-et-sécurité) ·
[Kubernetes](#kubernetes) · [Exploitation](#exploitation) · [Limites](#limites-et-perspectives)

## Réalisations

| Étape | Contenu |
|---|---|
| **Application** | Frontend React + TypeScript, 8 microservices FastAPI documentés (Swagger), authentification JWT et droits par rôle vérifiés côté backend |
| **Données** | PostgreSQL 16 avec un schéma par service et des migrations versionnées ; Redis 7 pour les événements, le cache et la révocation des sessions |
| **Conteneurs** | Une image par service, utilisateur non root, healthchecks ; toute la plateforme démarre en une commande |
| **Dapr** | Un sidecar par microservice : invocation de service, Pub/Sub, state store, politiques de résilience |
| **CI/CD** | GitHub Actions (tests, analyses de sécurité, images) et Jenkins (déploiement, vérification, retour arrière) |
| **Kubernetes** | Manifests Kustomize : probes, limites de ressources, NetworkPolicies, Ingress HTTPS, mises à jour progressives |
| **Supervision** | Sondes réelles sur chaque service, alertes, incidents automatiques, métriques Prometheus |

## Démarrage rapide

Prérequis : Docker Engine 24+, Docker Compose 2.17+, `make` et Python 3.

```bash
git clone https://github.com/maram0903/cloudtech-devops.git
cd cloudtech-devops
make env                        # crée .env avec des secrets aléatoires
docker compose up --build -d    # construit et démarre toute la plateforme
```

Ouvrir ensuite **http://localhost:3000**. Le premier démarrage prend quelques minutes, le temps de construire les images ;
`docker compose ps` doit afficher tous les conteneurs `healthy`.

<details>
<summary>Sans <code>make</code> (Windows)</summary>

```bash
python scripts/init_env.py
docker compose up --build -d
```
</details>

### Comptes de démonstration

Mot de passe commun : **`CloudTech@2026`**. Un clic sur une carte de l'écran de connexion remplit le formulaire.

| Rôle | E-mail | Accès |
|---|---|---|
| Administrateur | `admin@cloudtech360.demo` | Comptes, rôles, départements, paramètres, SLA, audit |
| Manager | `manager@cloudtech360.demo` | Équipes, employés, projets, tâches, indicateurs |
| Technicien IT | `tech@cloudtech360.demo` | Supervision, alertes, traitement des incidents |
| Employé | `employee@cloudtech360.demo` | Profil, tâches et projets affectés, notifications |

## Démonstration en 5 minutes

Le scénario central du projet, d'une panne jusqu'à sa résolution :

1. Se connecter en **technicien** (`tech@cloudtech360.demo`).
2. **Supervision** → choisir un service → **Panne totale**.
3. Une alerte critique est enregistrée et un incident `INC-10xx` s'ouvre automatiquement.
4. La cloche de notifications s'incrémente : l'événement est passé par Dapr.
5. **Incidents** → ouvrir l'incident → **Prendre en charge**, commenter, **Résoudre**, puis **Clôturer**.
6. **Rapports** : temps de résolution, respect des SLA et tendances sont à jour.
7. De retour sur le service, **Rétablissement** : l'alerte se résout toute seule.

**Pour montrer la résilience apportée par Dapr**, arrêter le service de notifications, puis déclarer un incident dans
l'interface :

```bash
docker compose stop notification-service
# … déclarer un incident dans l'interface …
docker compose start notification-service
```

La notification arrive au redémarrage : l'événement a été conservé, puis livré.

| Supervision | Incidents |
|---|---|
| ![Supervision](docs/images/supervision.png) | ![Incidents](docs/images/incidents.png) |
| **Projets** | **Rapports** |
| ![Projets](docs/images/projets.png) | ![Rapports](docs/images/rapports.png) |
| **Administration** | **Connexion** |
| ![Administration](docs/images/administration.png) | ![Connexion](docs/images/connexion.png) |

## Architecture

```mermaid
flowchart LR
    U[Navigateur] -->|:3000| F["Frontend Nginx<br/>React + passerelle /api"]
    F --> S["8 microservices FastAPI<br/>auth · admin · employee · project<br/>monitoring · incident · notification · reporting"]
    S <-->|localhost / jeton| D["8 sidecars Dapr"]
    D <-->|appels entre services| D
    D <-->|événements, état| R[(Redis)]
    S --> P[("PostgreSQL<br/>1 schéma par service")]
    PR[Prometheus] -.->|/metrics| S & D
```

| Service | Responsabilité |
|---|---|
| **auth** | Connexion, JWT, sessions, comptes, rôles et permissions |
| **admin** | Départements, paramètres, journal d'audit centralisé |
| **employee** | Employés, équipes, compétences |
| **project** | Projets, tâches, affectations |
| **monitoring** | Sondes, mesures, règles d'alerte, simulation de pannes |
| **incident** | Cycle de vie des incidents, assignation, SLA |
| **notification** | Notifications ciblées et préférences |
| **reporting** | Indicateurs consolidés et historique |

Seul le port 3000 est publié. PostgreSQL, Redis, les services et les sidecars restent sur le réseau privé.

```
├── frontend/              application React et passerelle Nginx
├── services/
│   ├── common/            bibliothèque partagée (sécurité, base de données, événements, Dapr…)
│   └── <service>/         Dockerfile, app/, migrations/, tests/
├── infra/                 configuration de Dapr, PostgreSQL, Redis et Prometheus
├── k8s/                   manifests Kubernetes (base et version locale)
├── scripts/               tests, génération de documentation, développement local
├── docs/                  architecture, API, événements
├── docker-compose.yml     plateforme complète
├── Jenkinsfile            déploiement continu
└── .github/workflows/     intégration continue
```

Documentation détaillée : [Architecture](docs/ARCHITECTURE.md) · [API](docs/API.md) · [Événements](docs/EVENTS.md) ·
[Kubernetes](k8s/README.md). Swagger de chaque service : `http://localhost:3000/api/<service>/docs`.

## Dapr

| Brique | Usage dans le projet | Apport |
|---|---|---|
| **Invocation de service** | Monitoring → Incident, Project → Employee, Reporting → tous… | Appels par identifiant, délais et reprises hors du code ; mTLS sur Kubernetes |
| **Pub/Sub** (Redis Streams) | Incidents, alertes, tâches, audit | Livraison « au moins une fois », reprises, topic de rebut |
| **State store** | Cache du reporting, marqueurs du simulateur | Stockage interchangeable, expiration automatique |
| **Resiliency** | Politiques communes aux 8 services | Réglage dans un seul fichier YAML |

Les choix de conception (ce qui passe par Dapr, ce qui n'y passe pas, et pourquoi) sont expliqués dans
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#dapr). Composants : [`infra/dapr/`](infra/dapr).

## Tests

| Niveau | Commande | Couverture |
|---|---|---|
| **Unitaires** (103) | `make test` | Règles métier, sécurité JWT et mots de passe, droits, SLA, intégration Dapr |
| **Acceptation** (30) | `make e2e` | Critères A1 à A5 du cahier des charges, sur la plateforme démarrée |

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e services/common bcrypt pytest
make test
make e2e        # plateforme démarrée
```

| Critère | Vérifié |
|---|---|
| **A1** | Connexion, refus des identifiants invalides, révocation à la déconnexion |
| **A2** | Droits par rôle appliqués côté backend (403) |
| **A3** | Création et relecture d'employés, projets et tâches ; validation des entrées |
| **A4** | Panne → alerte critique → incident → prise en charge → résolution |
| **A5** | Notifications reçues, indicateurs cohérents, audit alimenté par plusieurs services |

## CI/CD et sécurité

```mermaid
flowchart LR
    G[git push] --> T["Tests unitaires<br/>build frontend"]
    G --> Q["Hadolint · Gitleaks<br/>Semgrep"]
    T & Q --> B[Images Docker] --> V["Trivy"] --> E["Tests<br/>d'acceptation"] --> R["Publication GHCR<br/>(main)"]
    R --> J["Jenkins<br/>déploiement Kubernetes"] --> H{Pods sains ?}
    H -->|non| X[Retour arrière]
```

Un contrôle en échec bloque la suite. Le déploiement Jenkins est lancé avec le tag de l'image validée par la CI.

| Mesure | Mise en œuvre |
|---|---|
| Authentification | JWT signés, sessions révocables, mots de passe hachés avec bcrypt, blocage après 5 échecs |
| Autorisation | Permission exigée route par route, côté backend |
| Échanges internes | Jetons dédiés entre services et sidecars ; routes `/internal` et `/dapr` bloquées par la passerelle |
| Secrets | Générés dans `.env`, jamais versionnés ; Gitleaks analyse tout l'historique |
| Conteneurs | Utilisateur non root, images analysées par Trivy |
| Dépendances | Mises à jour proposées par Dependabot |

## Kubernetes

Les manifests couvrent trois namespaces : `crm` (application), `data` (PostgreSQL, Redis) et `observability` (Prometheus).
Avec les images construites localement :

```bash
dapr init -k --runtime-version 1.19.3 --wait
kubectl apply -f k8s/base/00-namespaces.yaml
# créer les secrets : voir k8s/README.md
kubectl apply -k k8s/overlays/local
kubectl -n crm get pods          # 2/2 : application + sidecar Dapr
```

Guide complet : [k8s/README.md](k8s/README.md).

## Exploitation

| Action | Commande |
|---|---|
| État des conteneurs | `make ps` |
| Logs d'un service, des sidecars | `make logs-incident`, `make logs-dapr` |
| Arrêter en conservant les données | `make down` |
| Supprimer aussi les données | `make reset-data` (demande confirmation) |
| Exposer les services et bases en local | `make up-dev` |
| Activer Prometheus (http://localhost:9090) | `docker compose --profile observability up -d` |
| Toutes les commandes | `make help` |

<details>
<summary>Variables d'environnement</summary>

| Variable | Rôle | Défaut |
|---|---|---|
| `POSTGRES_PASSWORD` | Mot de passe PostgreSQL | générée par `make env` |
| `JWT_SECRET` | Signature des JWT | générée par `make env` |
| `INTERNAL_API_KEY` | Jeton des appels internes | générée par `make env` |
| `DAPR_API_TOKEN` | Jeton des services vers leur sidecar | générée par `make env` |
| `APP_API_TOKEN` | Jeton des sidecars vers leur service | générée par `make env` |
| `POSTGRES_DB`, `POSTGRES_USER` | Base et utilisateur | `cloudtech` |
| `JWT_EXPIRES_MINUTES` | Durée d'une session | `120` |
| `SEED_DEMO_DATA`, `DEMO_PASSWORD` | Données de démonstration | `true`, `CloudTech@2026` |
| `SIMULATOR_INTERVAL_SECONDS` | Fréquence du simulateur (0 = désactivé) | `30` |
| `PROBE_INTERVAL_SECONDS` | Fréquence des sondes réelles | `15` |
| `FRONTEND_PORT` | Port publié | `3000` |
| `LOG_LEVEL` | Niveau des logs JSON | `INFO` |
</details>

<details>
<summary>Développement sans Docker</summary>

```bash
# PostgreSQL et Redis
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d postgres redis

# 8 services sur les ports 8001 à 8008 (appels directs, sans Dapr)
python3 -m venv .venv && . .venv/bin/activate
pip install -e services/common bcrypt
./scripts/dev_local.sh

# Frontend : http://localhost:5173
cd frontend && npm install && npm run dev
```

Une migration `services/<service>/migrations/NNN_description.sql` est appliquée automatiquement, une seule fois, au
démarrage du service.
</details>

## Limites et perspectives

- Les microservices de la plateforme sont sondés réellement ; les équipements d'exemple (routeur, NAS, messagerie…) sont
  **simulés**.
- PostgreSQL et Redis tournent en une seule instance : en production, prévoir des services managés avec sauvegardes.
- Pistes d'évolution : tableaux de bord Grafana, traces distribuées, autoscaling Kubernetes, chart Helm.

---

<div align="center">

Réalisé par **Maram Bahri** ([@maram0903](https://github.com/maram0903)) et **Mouna Rezgui** ([@mounarezgui-gif](https://github.com/mounarezgui-gif))

<sub>CloudTech 360 — projet académique, 2026</sub>

</div>
