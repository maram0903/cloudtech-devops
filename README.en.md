<div align="center">

# CloudTech 360

**IT administration and monitoring platform, built with a microservices architecture**

[Français](README.md) · **English**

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
![Prometheus](https://img.shields.io/badge/Prometheus-metrics-E6522C?logo=prometheus&logoColor=white)

![Dashboard](docs/images/tableau-de-bord.png)

</div>

CloudTech 360 brings team and project management, service monitoring and incident tracking together in a single
interface. When a service goes down, the platform detects it, opens an incident, notifies the technicians and updates
the indicators, with no human intervention.

> The application interface and the detailed documentation are in French.

## 🎥 Demo

The platform in action: autoscaling on Kubernetes, an outage detected and an incident opened automatically, and
notifications delivered after an interruption thanks to Dapr.

[▶️ Watch the CloudTech 360 demo on Vimeo](https://vimeo.com/1257951863)

## Contents

[What we built](#what-we-built) · [Quick start](#quick-start) · [Screenshots](#screenshots) ·
[Architecture](#architecture) · [Frontend](#frontend) · [Backend](#backend-and-data) · [Tests](#tests) ·
[CI/CD](#cicd) · [DevSecOps](#devsecops) · [Kubernetes](#kubernetes) · [Monitoring](#monitoring) · [Security](#security) ·
[Operations](#operations) · [Limitations](#limitations)

## What we built

| Area | Contents |
|---|---|
| **Frontend** | React + TypeScript application: dashboard, projects, monitoring, incidents, reports, administration |
| **Backend** | 8 FastAPI microservices documented with Swagger, role-based permissions checked on every request |
| **Data** | PostgreSQL 16 with one schema per service and versioned migrations; Redis 7 for caching and events |
| **Communication** | Direct calls and events between services, using Dapr |
| **Containers** | One image per service, non-root user, health checks, single-command startup |
| **Continuous integration** | GitHub Actions: tests, security scans, image build and publishing |
| **Deployment** | Jenkins pipeline and Kubernetes manifests (Kustomize), frontend autoscaling |
| **Monitoring** | Probes on every service, alerts, automatic incidents, Prometheus metrics |

## Quick start

Requirements: Docker Engine 24+, Docker Compose 2.17+, `make` and Python 3.

```bash
git clone https://github.com/maram0903/cloudtech-devops.git
cd cloudtech-devops
make env                        # creates .env with random secrets
docker compose up --build -d    # builds and starts the whole platform
```

The application is available at **http://localhost:3000**.

<details>
<summary>Without <code>make</code> (Windows)</summary>

```bash
python scripts/init_env.py
docker compose up --build -d
```
</details>

### Demo accounts

Shared password: **`CloudTech@2026`**. Clicking a card on the login screen fills in the form.

| Role | Email | Access |
|---|---|---|
| Administrator | `admin@cloudtech360.demo` | Accounts, roles, departments, settings, SLAs, audit |
| Manager | `manager@cloudtech360.demo` | Teams, employees, projects, tasks, indicators |
| IT technician | `tech@cloudtech360.demo` | Monitoring, alerts, incident handling |
| Employee | `employee@cloudtech360.demo` | Profile, assigned tasks and projects, notifications |

## Screenshots

| Monitoring | Incidents |
|---|---|
| ![Monitoring](docs/images/supervision.png) | ![Incidents](docs/images/incidents.png) |
| **Projects** | **Reports** |
| ![Projects](docs/images/projets.png) | ![Reports](docs/images/rapports.png) |
| **Administration** | **Login** |
| ![Administration](docs/images/administration.png) | ![Login](docs/images/connexion.png) |

## Architecture

```mermaid
flowchart LR
    U[Browser] -->|:3000| F["Frontend<br/>Nginx + React"]
    F -->|/api| S["8 FastAPI microservices<br/>auth · admin · employee · project<br/>monitoring · incident · notification · reporting"]
    S --> P[("PostgreSQL<br/>1 schema per service")]
    S <--> R[("Redis<br/>cache · events")]
    PR[Prometheus] -.->|metrics| S
```

| Service | Responsibility |
|---|---|
| **auth** | Login, JWT, sessions, accounts, roles and permissions |
| **admin** | Departments, settings, centralized audit log |
| **employee** | Employees, teams, skills |
| **project** | Projects, tasks, assignments |
| **monitoring** | Probes, measurements, alert rules, outage simulation |
| **incident** | Incident lifecycle, assignment, SLAs |
| **notification** | Targeted notifications and preferences |
| **reporting** | Consolidated indicators and history |

Only port 3000 is published: the microservices and databases stay on a private network.

**Communication between services.** A service that needs a response makes a direct call (monitoring asks for an incident
to be opened); a service that reports a fact publishes an event (the incident has been created, notifications follow).
These exchanges go through Dapr, which handles timeouts and retries, and keeps events until they are processed.
Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#dapr) (in French).

```
├── frontend/              React application and Nginx gateway
├── services/
│   ├── common/            shared library (security, database, events, Dapr…)
│   └── <service>/         Dockerfile, app/, migrations/, tests/
├── infra/                 Dapr, PostgreSQL, Redis and Prometheus configuration
├── k8s/                   Kubernetes manifests (base and local overlay)
├── scripts/               tests, documentation generation, local development
├── docs/                  architecture, API, events
├── docker-compose.yml     full platform
├── Jenkinsfile            continuous deployment
└── .github/workflows/     continuous integration
```

Detailed documentation (in French): [Architecture](docs/ARCHITECTURE.md) · [API](docs/API.md) · [Events](docs/EVENTS.md) ·
[Kubernetes](k8s/README.md) · [Appendix: Docker and Kubernetes commands](docs/COMMANDES.md). Swagger for each service:
`http://localhost:3000/api/<service>/docs`.

## Frontend

A **React 18 + TypeScript** application built with Vite and served by **Nginx**.

| Item | Role |
|---|---|
| `src/pages/` | One folder per area: projects, incidents, monitoring, employees, reports, administration… |
| `src/components/` | Reusable components: navigation, tables, forms, charts |
| `src/api/` | Single entry point for API calls: token, timeout, common error format |
| `src/auth/` | Session and routes protected according to the user's permissions |
| `nginx/default.conf` | Gateway: `/api/<service>/…` is forwarded to the right microservice |

If a service is down, the gateway returns a clear error and the rest of the application keeps working.

## Backend and data

The 8 services follow the same structure, give or take a few files:

| File | Contents |
|---|---|
| `app/main.py` | Service startup and demo data |
| `app/routes.py` | API endpoints and required permissions |
| `app/schemas.py` | Input validation |
| `migrations/` | Numbered SQL scripts, applied only once at startup |
| `tests/` | Unit tests |

Shared code (security, database, logging, metrics) lives in `services/common`. Each service reads only **its own**
PostgreSQL schema; to get another service's data, it goes through that service's API.

## Tests

| Level | Command | Coverage |
|---|---|---|
| **Unit** (103) | `make test` | Business rules, JWT and password security, permissions, SLAs, monitoring, communication |
| **Acceptance** (30) | `make e2e` | Criteria A1 to A5 of the project specification, against the running platform |

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e services/common bcrypt pytest
make test
make e2e        # with the platform running
```

| Criterion | What is verified |
|---|---|
| **A1** | Login, rejection of invalid credentials, revocation on logout |
| **A2** | Role-based permissions enforced by the backend (403) |
| **A3** | Creating and reading back employees, projects and tasks; input validation |
| **A4** | Outage → critical alert → incident → assignment → resolution |
| **A5** | Notifications received, consistent indicators, audit log fed by several services |

## CI/CD

```mermaid
flowchart LR
    G[git push] --> T["Unit tests<br/>frontend build"]
    G --> Q["Hadolint · Gitleaks<br/>Semgrep"]
    T & Q --> B[Docker images] --> V["Trivy"] --> E["Acceptance<br/>tests"] --> D["OWASP ZAP<br/>(DAST)"] --> R["Publish to GHCR<br/>(main)"]
    R --> J["Jenkins<br/>Kubernetes deployment"] --> H{Healthy pods?}
    H -->|no| X[Rollback]
```

Except for ZAP, which is informational, any failed check blocks the next steps: an image is published only if it has
passed every test.

| Tool | Role |
|---|---|
| **GitHub Actions** | Tests, builds and publishes images on every push to `main` |
| **Security checks** | Secrets, code, Dockerfiles, images and running application: see [DevSecOps](#devsecops) |
| **Jenkins** | Deploys the chosen version, checks the pods, rolls back on failure |

## DevSecOps

Security is built into the GitHub Actions pipeline: every `git push` to `main` and every pull request goes through these
checks before images are published.

| Check | Tool | Implementation | Blocking |
|---|---|---|:---:|
| **Secrets** | Gitleaks | Scans the entire Git history, not just the latest commit | Yes |
| **SAST** | Semgrep | Python, Docker and secrets rules; SARIF results sent to GitHub's *Security* tab | Yes |
| **Dockerfiles** | Hadolint | Fails from the `warning` level upward | Yes |
| **Images** | Trivy | Fails on any `CRITICAL` vulnerability that has a fix | Yes |
| **DAST** | OWASP ZAP | Passive scan of the running platform, with browser-based crawling; HTML and JSON report | No |
| **Dependencies** | Dependabot | Weekly updates: pip, npm, Docker images and GitHub Actions | – |

**At runtime**, application pods run as a non-root user (`runAsNonRoot`), without privilege escalation and with a
read-only file system. Published images are tagged with the commit SHA, linking each deployed version to its code.

Pipeline: [`.github/workflows/ci.yml`](.github/workflows/ci.yml)

## Kubernetes

Resources are split across three namespaces: `crm` (application), `data` (PostgreSQL, Redis) and
`observability` (Prometheus).

| Mechanism | Purpose |
|---|---|
| Health probes | Send traffic only to ready pods, restart those that are stuck |
| Requests and limits | Prevent one service from taking all the resources |
| Rolling updates | Start the new pod before stopping the old one |
| Autoscaling (HPA) | Scale the frontend from 2 to 6 pods when CPU exceeds 50%, then back down |
| NetworkPolicies | Deny traffic by default, allow only the necessary exchanges |
| Ingress | Single HTTPS entry point |

With locally built images:

```bash
dapr init -k --runtime-version 1.19.3 --wait
kubectl apply -f k8s/base/00-namespaces.yaml
# create the secrets: see k8s/README.md
kubectl apply -k k8s/overlays/local
kubectl -n crm get pods          # 2/2: application + Dapr sidecar
```

Full guide (in French): [k8s/README.md](k8s/README.md).

## Monitoring

- **In the application:** the `monitoring` service polls the others every 15 seconds and compares latency, CPU and
  memory against thresholds. An outage creates a critical alert and opens an incident.
- **Prometheus:** each service exposes the number and duration of its requests, its CPU and its memory usage.
- **Logs:** JSON format, with sensitive data masked.

```bash
docker compose --profile observability up -d    # Prometheus: http://localhost:9090
```

## Security

| Measure | Implementation |
|---|---|
| Authentication | Signed JWTs, revocable sessions, passwords hashed with bcrypt, lockout after 5 failures |
| Authorization | Permission required route by route, on the backend |
| Internal traffic | Dedicated tokens; internal routes blocked by the gateway |
| Secrets | Generated in `.env`, never committed; Gitleaks scans the entire history |
| Containers | Non-root user, images scanned by Trivy |

## Operations

| Action | Command |
|---|---|
| Container status | `make ps` |
| Logs for a service, for the sidecars | `make logs-incident`, `make logs-dapr` |
| Stop and keep the data | `make down` |
| Delete the data as well | `make reset-data` (asks for confirmation) |
| Expose services and databases locally | `make up-dev` |
| Enable Prometheus (http://localhost:9090) | `docker compose --profile observability up -d` |
| All commands | `make help` |

<details>
<summary>Environment variables</summary>

| Variable | Role | Default |
|---|---|---|
| `POSTGRES_PASSWORD` | PostgreSQL password | generated by `make env` |
| `JWT_SECRET` | JWT signing | generated by `make env` |
| `INTERNAL_API_KEY` | Token for internal calls | generated by `make env` |
| `DAPR_API_TOKEN` | Token from services to their sidecar | generated by `make env` |
| `APP_API_TOKEN` | Token from sidecars to their service | generated by `make env` |
| `POSTGRES_DB`, `POSTGRES_USER` | Database and user | `cloudtech` |
| `JWT_EXPIRES_MINUTES` | Session duration | `120` |
| `SEED_DEMO_DATA`, `DEMO_PASSWORD` | Demo data | `true`, `CloudTech@2026` |
| `SIMULATOR_INTERVAL_SECONDS` | Simulator interval (0 = disabled) | `30` |
| `PROBE_INTERVAL_SECONDS` | Real probe interval | `15` |
| `FRONTEND_PORT` | Published port | `3000` |
| `LOG_LEVEL` | JSON log level | `INFO` |
</details>

<details>
<summary>Development without Docker</summary>

```bash
# PostgreSQL and Redis
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d postgres redis

# 8 services on ports 8001 to 8008 (direct calls, without Dapr)
python3 -m venv .venv && . .venv/bin/activate
pip install -e services/common bcrypt
./scripts/dev_local.sh

# Frontend: http://localhost:5173
cd frontend && npm install && npm run dev
```

A migration named `services/<service>/migrations/NNN_description.sql` is applied automatically, only once, when the
service starts.
</details>

## Limitations

- The platform's microservices are genuinely probed; the sample equipment (router, NAS, mail server…) is **simulated**.
- PostgreSQL and Redis each run as a single instance.

---

<div align="center">

Built by **Maram Bahri** ([@maram0903](https://github.com/maram0903)) and **Mouna Rezgui** ([@mounarezgui-gif](https://github.com/mounarezgui-gif))

<sub>CloudTech 360 — academic project, 2026</sub>

</div>
