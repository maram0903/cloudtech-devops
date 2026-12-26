<div align="center">

# CloudTech 360

**Plateforme d'administration et de supervision IT, en architecture microservices**

**Français** · [English](README.en.md)

[![CI](https://github.com/maram0903/cloudtech-devops/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/maram0903/cloudtech-devops/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-8_microservices-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React_18-TypeScript-61DAFB?logo=react&logoColor=black)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-7-DC382D?logo=redis&logoColor=white)
![Dapr](https://img.shields.io/badge/Dapr-1.19-0D2192?logo=dapr&logoColor=white)
![Kubernetes](https://img.shields.io/badge/Kubernetes-Kustomize-326CE5?logo=kubernetes&logoColor=white)
![Jenkins](https://img.shields.io/badge/Jenkins-CD-D24939?logo=jenkins&logoColor=white)
![DevSecOps](https://img.shields.io/badge/DevSecOps-SAST_%C2%B7_DAST-2E7D32?logo=owasp&logoColor=white)
![Prometheus](https://img.shields.io/badge/Prometheus-m%C3%A9triques-E6522C?logo=prometheus&logoColor=white)

![Tableau de bord](docs/images/tableau-de-bord.png)

</div>

CloudTech 360 réunit dans une seule interface la gestion des équipes et des projets, la supervision des services et le
suivi des incidents. Quand un service tombe en panne, la plateforme le détecte, ouvre un incident, prévient les
techniciens et met à jour les indicateurs, sans intervention humaine.

## 🎥 Démonstration

La plateforme en action : autoscaling sur Kubernetes, panne détectée et incident ouvert automatiquement, notifications
livrées grâce à Dapr après une coupure.

[▶️ Voir la démo de CloudTech 360 sur Vimeo](https://vimeo.com/1257951863)

## Sommaire

[Réalisations](#réalisations) · [Démarrage](#démarrage-rapide) · [Aperçu](#aperçu) ·
[Architecture](#architecture) · [Frontend](#frontend) · [Backend](#backend-et-données) · [Tests](#tests) ·
[CI/CD](#cicd) · [DevSecOps](#devsecops) · [Kubernetes](#kubernetes) · [Supervision](#supervision) · [Sécurité](#sécurité) ·
[Exploitation](#exploitation) · [Limites](#limites)

## Réalisations

| Partie | Contenu |
|---|---|
| **Frontend** | Application React + TypeScript : tableau de bord, projets, supervision, incidents, rapports, administration |
| **Backend** | 8 microservices FastAPI documentés avec Swagger, droits par rôle vérifiés à chaque requête |
| **Données** | PostgreSQL 16 avec un schéma par service et des migrations versionnées ; Redis 7 pour le cache et les événements |
| **Communication** | Appels directs et événements entre services, avec Dapr |
| **Conteneurs** | Une image par service, utilisateur non root, contrôles de santé, démarrage en une commande |
| **Intégration continue** | GitHub Actions : tests, analyses de sécurité, construction et publication des images |
| **Déploiement** | Pipeline Jenkins et manifests Kubernetes (Kustomize), autoscaling du frontend |
| **Supervision** | Sondes sur chaque service, alertes, incidents automatiques, métriques Prometheus |

## Démarrage rapide

Prérequis : Docker Engine 24+, Docker Compose 2.17+, `make` et Python 3.

```bash
git clone https://github.com/maram0903/cloudtech-devops.git
cd cloudtech-devops
make env                        # crée .env avec des secrets aléatoires
docker compose up --build -d    # construit et démarre toute la plateforme
```

L'application est disponible sur **http://localhost:3000**.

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

## Aperçu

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
    U[Navigateur] -->|:3000| F["Frontend<br/>Nginx + React"]
    F -->|/api| S["8 microservices FastAPI<br/>auth · admin · employee · project<br/>monitoring · incident · notification · reporting"]
    S --> P[("PostgreSQL<br/>1 schéma par service")]
    S <--> R[("Redis<br/>cache · événements")]
    PR[Prometheus] -.->|métriques| S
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

Seul le port 3000 est publié : les microservices et les bases de données restent sur un réseau privé.

**Communication entre services.** Un service qui attend une réponse fait un appel direct (la supervision demande
l'ouverture d'un incident) ; un service qui signale un fait publie un événement (l'incident est créé, les notifications
suivent). Ces échanges passent par Dapr, qui gère les délais, les nouvelles tentatives et conserve les événements tant
qu'ils ne sont pas traités. Détails : [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#dapr).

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
[Kubernetes](k8s/README.md) · [Annexe : commandes Docker et Kubernetes](docs/COMMANDES.md). Swagger de chaque service :
`http://localhost:3000/api/<service>/docs`.

## Frontend

Application **React 18 + TypeScript** construite avec Vite, puis servie par **Nginx**.

| Élément | Rôle |
|---|---|
| `src/pages/` | Un dossier par espace : projets, incidents, supervision, employés, rapports, administration… |
| `src/components/` | Composants réutilisables : navigation, tableaux, formulaires, graphiques |
| `src/api/` | Point unique d'appel aux API : jeton, délai d'attente, format d'erreur commun |
| `src/auth/` | Session et routes protégées selon les permissions de l'utilisateur |
| `nginx/default.conf` | Passerelle : `/api/<service>/…` est transmis au bon microservice |

Si un service est arrêté, la passerelle renvoie une erreur claire et le reste de l'application continue de fonctionner.

## Backend et données

Les 8 services sont construits sur le même modèle, à quelques fichiers près :

| Fichier | Contenu |
|---|---|
| `app/main.py` | Démarrage du service et données de démonstration |
| `app/routes.py` | Points d'entrée de l'API et permissions exigées |
| `app/schemas.py` | Validation des données reçues |
| `migrations/` | Scripts SQL numérotés, appliqués une seule fois au démarrage |
| `tests/` | Tests unitaires |

Le code commun (sécurité, base de données, journaux, métriques) est dans `services/common`. Chaque service ne lit que
**son** schéma PostgreSQL ; pour les données d'un autre, il passe par son API.

## Tests

| Niveau | Commande | Couverture |
|---|---|---|
| **Unitaires** (103) | `make test` | Règles métier, sécurité JWT et mots de passe, droits, SLA, supervision, communication |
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

## CI/CD

```mermaid
flowchart LR
    G[git push] --> T["Tests unitaires<br/>build frontend"]
    G --> Q["Hadolint · Gitleaks<br/>Semgrep"]
    T & Q --> B[Images Docker] --> V["Trivy"] --> E["Tests<br/>d'acceptation"] --> D["OWASP ZAP<br/>(DAST)"] --> R["Publication GHCR<br/>(main)"]
    R --> J["Jenkins<br/>déploiement Kubernetes"] --> H{Pods sains ?}
    H -->|non| X[Retour arrière]
```

Hors ZAP, informatif, un contrôle en échec bloque la suite : une image n'est publiée que si elle a passé tous les tests.

| Outil | Rôle |
|---|---|
| **GitHub Actions** | Tests, construction et publication des images à chaque envoi sur `main` |
| **Contrôles de sécurité** | Secrets, code, Dockerfiles, images et application démarrée : voir [DevSecOps](#devsecops) |
| **Jenkins** | Déploiement de la version choisie, contrôle des pods, retour arrière en cas d'échec |

## DevSecOps

La sécurité est intégrée au pipeline GitHub Actions : chaque `git push` sur `main` et chaque pull request passent par
ces contrôles avant la publication des images.

| Contrôle | Outil | Mise en œuvre | Bloquant |
|---|---|---|:---:|
| **Secrets** | Gitleaks | Analyse de tout l'historique Git, pas seulement du dernier commit | Oui |
| **SAST** | Semgrep | Règles Python, Docker et secrets ; résultats SARIF envoyés dans l'onglet *Security* de GitHub | Oui |
| **Dockerfiles** | Hadolint | Échec dès le niveau `warning` | Oui |
| **Images** | Trivy | Échec sur toute vulnérabilité `CRITICAL` qui a un correctif | Oui |
| **DAST** | OWASP ZAP | Scan passif de la plateforme démarrée, avec exploration par navigateur ; rapport HTML et JSON | Non |
| **Dépendances** | Dependabot | Mises à jour hebdomadaires : pip, npm, images Docker et GitHub Actions | – |

**Côté exécution**, les pods applicatifs tournent sans utilisateur root (`runAsNonRoot`), sans élévation de privilèges et
avec un système de fichiers en lecture seule. Les images publiées portent le SHA du commit, ce qui relie chaque version
déployée à son code.

Pipeline : [`.github/workflows/ci.yml`](.github/workflows/ci.yml)

## Kubernetes

Les ressources sont réparties dans trois namespaces : `crm` (application), `data` (PostgreSQL, Redis) et
`observability` (Prometheus).

| Mécanisme | Utilité |
|---|---|
| Sondes de santé | N'envoyer du trafic qu'aux pods prêts, redémarrer ceux qui sont bloqués |
| Requests et limits | Empêcher un service de prendre toutes les ressources |
| Mises à jour progressives | Démarrer le nouveau pod avant d'arrêter l'ancien |
| Autoscaling (HPA) | Passer le frontend de 2 à 6 pods quand le CPU dépasse 50 %, puis redescendre |
| NetworkPolicies | Refuser le trafic par défaut, n'autoriser que les échanges utiles |
| Ingress | Point d'entrée HTTPS unique |

Avec les images construites localement :

```bash
dapr init -k --runtime-version 1.19.3 --wait
kubectl apply -f k8s/base/00-namespaces.yaml
# créer les secrets : voir k8s/README.md
kubectl apply -k k8s/overlays/local
kubectl -n crm get pods          # 2/2 : application + sidecar Dapr
```

Guide complet : [k8s/README.md](k8s/README.md).

## Supervision

- **Dans l'application :** le service `monitoring` interroge les autres toutes les 15 secondes et compare latence,
  processeur et mémoire à des seuils. Une indisponibilité crée une alerte critique et ouvre un incident.
- **Prometheus :** chaque service expose le nombre et la durée de ses requêtes, son processeur et sa mémoire.
- **Journaux :** format JSON, avec masquage des données sensibles.

```bash
docker compose --profile observability up -d    # Prometheus : http://localhost:9090
```

## Sécurité

| Mesure | Mise en œuvre |
|---|---|
| Authentification | JWT signés, sessions révocables, mots de passe hachés avec bcrypt, blocage après 5 échecs |
| Autorisation | Permission exigée route par route, côté backend |
| Échanges internes | Jetons dédiés ; routes internes bloquées par la passerelle |
| Secrets | Générés dans `.env`, jamais versionnés ; Gitleaks analyse tout l'historique |
| Conteneurs | Utilisateur non root, images analysées par Trivy |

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

## Limites

- Les microservices de la plateforme sont sondés réellement ; les équipements d'exemple (routeur, NAS, messagerie…) sont
  **simulés**.
- PostgreSQL et Redis tournent en une seule instance.

---

<div align="center">

Réalisé par **Maram Bahri** ([@maram0903](https://github.com/maram0903)) et **Mouna Rezgui** ([@mounarezgui-gif](https://github.com/mounarezgui-gif))

<sub>CloudTech 360 — projet académique, 2026</sub>

</div>
