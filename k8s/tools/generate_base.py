#!/usr/bin/env python3
"""Génère les manifests Kubernetes de base (k8s/base) à partir des sources du dépôt.

Usage : python k8s/tools/generate_base.py     (à relancer après une modification de
infra/ (y compris infra/dapr/resources) ou de frontend/nginx/default.conf, pour que les ConfigMaps restent synchronisées)
"""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "k8s" / "base"
IMAGE_PREFIX = "cloudtech360"           # nom local des images (docker-compose)
TAG = "1.0.0"
SERVICES = ["auth", "admin", "employee", "project", "monitoring", "incident", "notification", "reporting"]
APP_NS, DATA_NS, OBS_NS = "crm", "data", "observability"


class Literal(str):
    pass


def _literal_representer(dumper, data):
    return dumper.represent_scalar("tag:yaml.org,2002:str", data, style="|")


yaml.add_representer(Literal, _literal_representer, Dumper=yaml.SafeDumper)
yaml.SafeDumper.ignore_aliases = lambda self, data: True  # pas d'ancres YAML dans les manifests


def dump(docs: list[dict], path: Path, header: str) -> None:
    body = yaml.safe_dump_all(docs, sort_keys=False, default_flow_style=False, allow_unicode=True, width=120)
    path.write_text(f"# {header}\n# NE PAS MODIFIER À LA MAIN : généré par k8s/tools/generate_base.py\n{body}",
                    encoding="utf-8")


def labels(component: str, ns: str = APP_NS) -> dict:
    return {"app.kubernetes.io/name": component, "app.kubernetes.io/part-of": "cloudtech360",
            "app.kubernetes.io/managed-by": "kustomize"}


def secure_container_context() -> dict:
    return {
        "allowPrivilegeEscalation": False,
        "readOnlyRootFilesystem": True,
        "capabilities": {"drop": ["ALL"]},
    }


SECURE_POD = {"runAsNonRoot": True, "runAsUser": 10001, "runAsGroup": 10001,
               "seccompProfile": {"type": "RuntimeDefault"}}


# ------------------------------------------------------------------ Namespaces & comptes
def namespaces() -> list[dict]:
    out = []
    for ns, purpose in ((APP_NS, "Frontend, passerelle et microservices métier"),
                        (DATA_NS, "PostgreSQL et Redis, non exposés à Internet"),
                        (OBS_NS, "Prometheus et composants d'observabilité")):
                out.append({"apiVersion": "v1", "kind": "Namespace",
                    "metadata": {"name": ns, "labels": labels(ns), "annotations": {"purpose": purpose}}})
    for ns in (APP_NS, DATA_NS):
        out.append({"apiVersion": "v1", "kind": "ServiceAccount",
                    "metadata": {"name": "cloudtech-app" if ns == APP_NS else "cloudtech-data", "namespace": ns,
                                 "labels": labels(ns)},
                    "automountServiceAccountToken": False})  # aucun accès à l'API Kubernetes
    return out


# ------------------------------------------------------------------ Configuration
def config_map() -> list[dict]:
    data = {
        "LOG_LEVEL": "INFO",
        "POSTGRES_HOST": f"postgres.{DATA_NS}.svc.cluster.local",
        "POSTGRES_PORT": "5432",
        "POSTGRES_DB": "cloudtech",
        "POSTGRES_USER": "cloudtech",
        "REDIS_URL": f"redis://redis.{DATA_NS}.svc.cluster.local:6379/0",
        "JWT_EXPIRES_MINUTES": "120",
        "REFRESH_EXPIRES_DAYS": "14",
        "PASSWORD_RESET_MINUTES": "30",
        "PUBLIC_APP_URL": "https://cloudtech.example.com",
        "CORS_ORIGINS": "https://cloudtech.example.com",
        "PASSWORD_RESET_DELIVERY": "smtp",
        "SMTP_HOST": "smtp.example.com",
        "SMTP_PORT": "587",
        "SMTP_FROM": "CloudTech 360 <no-reply@example.com>",
        "SEED_DEMO_DATA": "false",          # jamais de données fictives en production
        "DAPR_ENABLED": "true",             # sidecar injecté, joint sur localhost:3500
        "HTTP_TIMEOUT_SECONDS": "3",
        "HTTP_RETRIES": "2",
        "PROBE_INTERVAL_SECONDS": "15",
        "SIMULATOR_INTERVAL_SECONDS": "0",  # supervision réelle uniquement
        "SNAPSHOT_INTERVAL_SECONDS": "600",
        "PROMETHEUS_URL": "http://prometheus.observability.svc.cluster.local:9090",
    }
    return [{"apiVersion": "v1", "kind": "ConfigMap",
             "metadata": {"name": "cloudtech-config", "namespace": APP_NS, "labels": labels("config")},
             "data": data}]


# ------------------------------------------------------------------ Données
def postgres() -> list[dict]:
    init_sql = (ROOT / "infra/postgres/init/01-schemas.sql").read_text(encoding="utf-8")
    return [
        {"apiVersion": "v1", "kind": "ConfigMap",
         "metadata": {"name": "postgres-init", "namespace": DATA_NS, "labels": labels("postgres")},
         "data": {"01-schemas.sql": Literal(init_sql)}},
        {"apiVersion": "v1", "kind": "Service",
         "metadata": {"name": "postgres", "namespace": DATA_NS, "labels": labels("postgres")},
         "spec": {"selector": {"app.kubernetes.io/name": "postgres"}, "clusterIP": "None",
                  "ports": [{"name": "pg", "port": 5432, "targetPort": 5432}]}},
        {"apiVersion": "apps/v1", "kind": "StatefulSet",
         "metadata": {"name": "postgres", "namespace": DATA_NS, "labels": labels("postgres")},
         "spec": {
             "serviceName": "postgres", "replicas": 1,
             "selector": {"matchLabels": {"app.kubernetes.io/name": "postgres"}},
             "template": {
                 "metadata": {"labels": labels("postgres")},
                 "spec": {
                     "serviceAccountName": "cloudtech-data", "securityContext": {"seccompProfile": {"type": "RuntimeDefault"}},
                     "containers": [{
                         "name": "postgres", "image": "postgres:16.6-alpine",
                         "ports": [{"containerPort": 5432, "name": "pg"}],
                         "env": [
                             {"name": "POSTGRES_DB", "value": "cloudtech"},
                             {"name": "POSTGRES_USER", "value": "cloudtech"},
                             {"name": "PGDATA", "value": "/var/lib/postgresql/data/pgdata"},
                             {"name": "POSTGRES_PASSWORD", "valueFrom": {"secretKeyRef": {
                                 "name": "cloudtech-secrets", "key": "POSTGRES_PASSWORD"}}}],
                         "volumeMounts": [
                             {"name": "data", "mountPath": "/var/lib/postgresql/data"},
                             {"name": "init", "mountPath": "/docker-entrypoint-initdb.d", "readOnly": True}],
                         "readinessProbe": {"exec": {"command": ["pg_isready", "-U", "cloudtech", "-d", "cloudtech"]},
                                            "periodSeconds": 10},
                         "livenessProbe": {"exec": {"command": ["pg_isready", "-U", "cloudtech", "-d", "cloudtech"]},
                                           "initialDelaySeconds": 30, "periodSeconds": 20},
                         "resources": {"requests": {"cpu": "250m", "memory": "256Mi"},
                                       "limits": {"cpu": "1", "memory": "1Gi"}},
                     }],
                     "volumes": [{"name": "init", "configMap": {"name": "postgres-init"}}],
                 }},
             "volumeClaimTemplates": [{"metadata": {"name": "data"},
                                       "spec": {"accessModes": ["ReadWriteOnce"],
                                                "resources": {"requests": {"storage": "10Gi"}}}}],
         }},
    ]


def redis() -> list[dict]:
    conf = (ROOT / "infra/redis/redis.conf").read_text(encoding="utf-8")
    return [
        {"apiVersion": "v1", "kind": "ConfigMap",
         "metadata": {"name": "redis-config", "namespace": DATA_NS, "labels": labels("redis")},
         "data": {"redis.conf": Literal(conf)}},
        {"apiVersion": "v1", "kind": "Service",
         "metadata": {"name": "redis", "namespace": DATA_NS, "labels": labels("redis")},
         "spec": {"selector": {"app.kubernetes.io/name": "redis"}, "clusterIP": "None",
                  "ports": [{"name": "redis", "port": 6379, "targetPort": 6379}]}},
        {"apiVersion": "apps/v1", "kind": "StatefulSet",
         "metadata": {"name": "redis", "namespace": DATA_NS, "labels": labels("redis")},
         "spec": {
             "serviceName": "redis", "replicas": 1,
             "selector": {"matchLabels": {"app.kubernetes.io/name": "redis"}},
             "template": {
                 "metadata": {"labels": labels("redis")},
                 "spec": {
                     "serviceAccountName": "cloudtech-data",
                     "securityContext": {**SECURE_POD, "runAsUser": 999, "runAsGroup": 999},
                     "containers": [{
                         "name": "redis", "image": "redis:7.4.1-alpine",
                         "command": ["redis-server", "/usr/local/etc/redis/redis.conf"],
                         "ports": [{"containerPort": 6379, "name": "redis"}],
                         "volumeMounts": [{"name": "data", "mountPath": "/data"},
                                          {"name": "config", "mountPath": "/usr/local/etc/redis", "readOnly": True}],
                         "readinessProbe": {"exec": {"command": ["redis-cli", "ping"]}, "periodSeconds": 10},
                         "livenessProbe": {"exec": {"command": ["redis-cli", "ping"]}, "initialDelaySeconds": 15,
                                           "periodSeconds": 20},
                         "resources": {"requests": {"cpu": "100m", "memory": "128Mi"},
                                       "limits": {"cpu": "500m", "memory": "256Mi"}},
                         "securityContext": secure_container_context(),
                     }],
                     "volumes": [{"name": "config", "configMap": {"name": "redis-config"}}],
                 }},
             "volumeClaimTemplates": [{"metadata": {"name": "data"},
                                       "spec": {"accessModes": ["ReadWriteOnce"],
                                                "resources": {"requests": {"storage": "2Gi"}}}}],
         }},
    ]


# ------------------------------------------------------------------ Dapr
DAPR_CONFIG = "cloudtech-dapr"
DRAIN_SECONDS = 45
DAPR_TOKENS = {"DAPR_API_TOKEN": "dapr-api-token", "APP_API_TOKEN": "app-api-token"}  # variable → Secret (clé « token »)


def dapr_annotations(app: str, port: int) -> dict:
    """Annotations lues par l'injecteur Dapr. Il crée aussi le Service « <app>-dapr » (gRPC interne, métriques)."""
    return {
        "dapr.io/enabled": "true",
        "dapr.io/app-id": app,
        "dapr.io/app-port": str(port),
        "dapr.io/config": DAPR_CONFIG,
        "dapr.io/api-token-secret": DAPR_TOKENS["DAPR_API_TOKEN"],
        "dapr.io/app-token-secret": DAPR_TOKENS["APP_API_TOKEN"],
        # Application arrêtée ou base indisponible : la consommation des événements est suspendue
        "dapr.io/enable-app-health-check": "true",
        "dapr.io/app-health-check-path": "/health",
        "dapr.io/app-health-probe-timeout": "2000",
        "dapr.io/disable-builtin-k8s-secret-store": "true",  # le sidecar n'a pas à lire les Secrets
        "dapr.io/block-shutdown-duration": f"{DRAIN_SECONDS}s",
        "dapr.io/log-as-json": "true",
        "dapr.io/sidecar-seccomp-profile-type": "RuntimeDefault",
        "dapr.io/sidecar-cpu-request": "50m",
        "dapr.io/sidecar-memory-request": "64Mi",
        "dapr.io/sidecar-cpu-limit": "300m",
        "dapr.io/sidecar-memory-limit": "256Mi",
    }


def dapr_resources() -> list[dict]:
    """Mêmes ressources que Docker Compose, avec l'adresse de Redis dans le cluster."""
    docs = [{"apiVersion": "dapr.io/v1alpha1", "kind": "Configuration",
             "metadata": {"name": DAPR_CONFIG, "namespace": APP_NS, "labels": labels("dapr")},
             "spec": {"metric": {"enabled": True, "http": {"increasedCardinality": False}}}}]
    for path in sorted((ROOT / "infra/dapr/resources").glob("*.yaml")):
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
        doc["metadata"] |= {"namespace": APP_NS, "labels": labels("dapr")}
        if doc["kind"] == "Component":
            for item in doc["spec"]["metadata"]:
                if item["name"] == "redisHost":
                    item["value"] = f"redis.{DATA_NS}.svc.cluster.local:6379"
        docs.append(doc)
    return docs


# ------------------------------------------------------------------ Microservices
def service_pair(name: str, port: int, image: str, env: list[dict]) -> list[dict]:
    selector = {"app.kubernetes.io/name": name}
    deployment = {
        "apiVersion": "apps/v1", "kind": "Deployment",
        "metadata": {"name": name, "namespace": APP_NS, "labels": labels(name)},
        "spec": {
            "replicas": 1,
            "strategy": {"type": "RollingUpdate", "rollingUpdate": {"maxUnavailable": 0, "maxSurge": 1}},
            "selector": {"matchLabels": selector},
            "template": {
                "metadata": {"labels": labels(name), "annotations": {"prometheus.io/scrape": "true",
                                                                    "prometheus.io/port": str(port),
                                                                    "prometheus.io/path": "/metrics"}},
                "spec": {
                    "serviceAccountName": "cloudtech-app",
                    "securityContext": SECURE_POD,
                    "containers": [{
                        "name": name, "image": image,
                        "ports": [{"containerPort": port, "name": "http"}],
                        "envFrom": [{"configMapRef": {"name": "cloudtech-config"}}],
                        "env": env,
                        "startupProbe": {"httpGet": {"path": "/health", "port": "http"},
                                         "periodSeconds": 2, "failureThreshold": 30},
                        "readinessProbe": {"httpGet": {"path": "/health", "port": "http"}, "periodSeconds": 10},
                        "livenessProbe": {"httpGet": {"path": "/health", "port": "http"}, "periodSeconds": 20,
                                          "failureThreshold": 3},
                        "resources": {"requests": {"cpu": "100m", "memory": "128Mi"},
                                      "limits": {"cpu": "500m", "memory": "384Mi"}},
                        "securityContext": secure_container_context(),
                        "volumeMounts": [{"name": "tmp", "mountPath": "/tmp"}],
                    }],
                    "volumes": [{"name": "tmp", "emptyDir": {}}],
                },
            },
        },
    }
    service = {
        "apiVersion": "v1", "kind": "Service",
        "metadata": {"name": name, "namespace": APP_NS,
                     "labels": labels(name)},
        "spec": {"selector": selector, "ports": [{"name": "http", "port": port, "targetPort": "http"}]},
    }
    return [deployment, service]


def microservices() -> list[dict]:
    docs: list[dict] = []
    for svc in SERVICES:
        env = [
            {"name": "SERVICE_NAME", "value": svc},
            {"name": "DB_SCHEMA", "value": svc},
            {"name": "ROOT_PATH", "value": f"/api/{svc}"},
            {"name": "JWT_SECRET", "valueFrom": {"secretKeyRef": {"name": "cloudtech-secrets", "key": "JWT_SECRET"}}},
            {"name": "INTERNAL_API_KEY", "valueFrom": {"secretKeyRef": {"name": "cloudtech-secrets", "key": "INTERNAL_API_KEY"}}},
            {"name": "POSTGRES_PASSWORD", "valueFrom": {"secretKeyRef": {"name": "cloudtech-secrets", "key": "POSTGRES_PASSWORD"}}},
            {"name": "SMTP_PASSWORD", "valueFrom": {"secretKeyRef": {"name": "cloudtech-secrets", "key": "SMTP_PASSWORD", "optional": True}}},
        ]
        env += [{"name": var, "valueFrom": {"secretKeyRef": {"name": secret, "key": "token"}}}
                for var, secret in DAPR_TOKENS.items()]
        pair = service_pair(f"{svc}-service", 8000, f"{IMAGE_PREFIX}/{svc}-service:{TAG}", env)
        pair[0]["spec"]["template"]["metadata"]["annotations"] |= dapr_annotations(f"{svc}-service", 8000)
        # Mise à jour sans coupure : les autres sidecars gardent l'ancienne adresse jusqu'à l'expiration du DNS (30 s).
        # L'ancien pod continue donc de répondre pendant DRAIN_SECONDS avant de s'arrêter.
        pod = pair[0]["spec"]["template"]["spec"]
        pod["terminationGracePeriodSeconds"] = DRAIN_SECONDS + 30
        pod["containers"][0]["lifecycle"] = {"preStop": {"exec": {"command": ["sleep", str(DRAIN_SECONDS)]}}}
        docs += pair
    return docs


def frontend() -> list[dict]:
    # Configuration Nginx : le resolver Docker (127.0.0.11) est remplacé par le DNS du cluster
    conf = (ROOT / "frontend/nginx/default.conf").read_text(encoding="utf-8")
    conf = conf.replace("resolver 127.0.0.11 valid=10s ipv6=off;",
                        "resolver 10.96.0.10 valid=10s ipv6=off;")
    # nginx n'ajoute pas le suffixe du namespace : on donne le nom complet du service
    conf = conf.replace("proxy_pass http://$svc-service:8000/",
                        "proxy_pass http://$svc-service.crm.svc.cluster.local:8000/")
    assert "10.96.0.10" in conf and "svc.cluster.local:8000" in conf, "remplacement nginx non appliqué"
    docs = [{"apiVersion": "v1", "kind": "ConfigMap",
             "metadata": {"name": "frontend-nginx", "namespace": APP_NS, "labels": labels("frontend")},
             "data": {"default.conf": Literal(conf)}}]
    front = service_pair("frontend", 8080, f"{IMAGE_PREFIX}/frontend:{TAG}", [])
    dep = front[0]
    container = dep["spec"]["template"]["spec"]["containers"][0]
    container.pop("envFrom")
    container["startupProbe"] = {"httpGet": {"path": "/healthz", "port": "http"}, "periodSeconds": 2, "failureThreshold": 15}
    container["readinessProbe"] = {"httpGet": {"path": "/healthz", "port": "http"}, "periodSeconds": 10}
    container["livenessProbe"] = {"httpGet": {"path": "/healthz", "port": "http"}, "periodSeconds": 20}
    dep["spec"].pop("replicas")  # nombre de pods géré par l'autoscaler (voir autoscaling)
    dep["spec"]["template"]["spec"]["volumes"] = [{"name": "tmp", "emptyDir": {}},
                                                  {"name": "cache", "emptyDir": {}},
                                                  {"name": "nginx-conf", "configMap": {"name": "frontend-nginx"}}]
    container["volumeMounts"] = [
        {"name": "tmp", "mountPath": "/tmp"},
        {"name": "cache", "mountPath": "/var/cache/nginx"},
        {"name": "nginx-conf", "mountPath": "/etc/nginx/conf.d/default.conf", "subPath": "default.conf",
         "readOnly": True}]
    container["securityContext"] = secure_container_context()
    dep["spec"]["template"]["spec"]["securityContext"] = {**SECURE_POD, "runAsUser": 101, "runAsGroup": 101}
    docs += front
    return docs


def autoscaling() -> list[dict]:
    """Le frontend passe de 2 à 6 pods selon le CPU consommé (nécessite metrics-server)."""
    return [{
        "apiVersion": "autoscaling/v2", "kind": "HorizontalPodAutoscaler",
        "metadata": {"name": "frontend", "namespace": APP_NS, "labels": labels("frontend")},
        "spec": {
            "scaleTargetRef": {"apiVersion": "apps/v1", "kind": "Deployment", "name": "frontend"},
            "minReplicas": 2, "maxReplicas": 6,
            "metrics": [{"type": "Resource",
                         "resource": {"name": "cpu", "target": {"type": "Utilization", "averageUtilization": 50}}}],
            # Réduction après 30 s de calme au lieu de 5 min par défaut : visible pendant une démonstration
            "behavior": {"scaleDown": {"stabilizationWindowSeconds": 30}},
        },
    }]


def ingress() -> list[dict]:
    return [{
        "apiVersion": "networking.k8s.io/v1", "kind": "Ingress",
        "metadata": {"name": "cloudtech-ingress", "namespace": APP_NS, "labels": labels("ingress"),
                     "annotations": {"nginx.ingress.kubernetes.io/proxy-body-size": "2m"}},
        "spec": {
            "ingressClassName": "nginx",
            "tls": [{"hosts": ["cloudtech.example.com"], "secretName": "cloudtech-tls"}],
            "rules": [{"host": "cloudtech.example.com",
                       "http": {"paths": [{"path": "/", "pathType": "Prefix",
                                           "backend": {"service": {"name": "frontend", "port": {"name": "http"}}}}]}}],
        },
    }]


def network_policies() -> list[dict]:
    def policy(name, ns, pod_selector, ingress_rules=None, egress_rules=None, types=("Ingress",)):
        spec = {"podSelector": pod_selector, "policyTypes": list(types)}
        if ingress_rules is not None:
            spec["ingress"] = ingress_rules
        if egress_rules is not None:
            spec["egress"] = egress_rules
        return {"apiVersion": "networking.k8s.io/v1", "kind": "NetworkPolicy",
                "metadata": {"name": name, "namespace": ns, "labels": labels(name)}, "spec": spec}

    def ns_sel(ns):
        return {"namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": ns}}}

    not_frontend = {"matchExpressions": [{"key": "app.kubernetes.io/name", "operator": "NotIn", "values": ["frontend"]}]}

    return [
        # Par défaut, aucune connexion entrante n'est autorisée dans crm
        policy("default-deny-ingress", APP_NS, {}, ingress_rules=[]),
        # Le contrôleur Ingress atteint uniquement le frontend
                policy("allow-ingress-to-frontend", APP_NS, {"matchLabels": {"app.kubernetes.io/name": "frontend"}},
               ingress_rules=[{"from": [{"namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": "ingress-nginx"}}},
                                        {"podSelector": {"matchLabels": {"app.kubernetes.io/name": "monitoring-service"}}}],
                               "ports": [{"port": 8080, "protocol": "TCP"}]}]),
        # Les microservices acceptent le trafic du frontend, des autres services et de Prometheus
        policy("allow-internal-to-services", APP_NS, {"matchExpressions": [{"key": "app.kubernetes.io/name", "operator": "NotIn", "values": ["frontend"]}]},
               ingress_rules=[{"from": [{"podSelector": {}}, {"namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": OBS_NS}}}],
                               "ports": [{"port": 8000, "protocol": "TCP"}]}]),
        # Sidecars Dapr : gRPC interne entre microservices (jamais depuis le frontend), métriques pour Prometheus
        policy("allow-dapr-sidecars", APP_NS, not_frontend,
               ingress_rules=[{"from": [{"podSelector": not_frontend}], "ports": [{"port": 50002, "protocol": "TCP"}]},
                              {"from": [ns_sel(OBS_NS)], "ports": [{"port": 9090, "protocol": "TCP"}]}]),
        # PostgreSQL et Redis : uniquement depuis crm
        policy("allow-app-to-data", DATA_NS, {}, ingress_rules=[{"from": [ns_sel(APP_NS)],
                                                                 "ports": [{"port": 5432, "protocol": "TCP"},
                                                                           {"port": 6379, "protocol": "TCP"}]}]),
    ]


def secret_example() -> str:
    return """# Modèle de Secret — NE JAMAIS committer de vraies valeurs.
# Création recommandée (sans fichier) :
#   kubectl -n crm create secret generic cloudtech-secrets \\
#     --from-literal=POSTGRES_PASSWORD="$(openssl rand -base64 24)" \\
#     --from-literal=JWT_SECRET="$(openssl rand -base64 48)" \\
#     --from-literal=INTERNAL_API_KEY="$(openssl rand -base64 32)" \\
#     --from-literal=SMTP_PASSWORD="<mot de passe SMTP>"
# Le même POSTGRES_PASSWORD doit exister dans le namespace data (lu par PostgreSQL) :
#   kubectl -n data create secret generic cloudtech-secrets --from-literal=POSTGRES_PASSWORD=...
# Jetons Dapr (application → sidecar, et sidecar → application) ; la clé doit s'appeler « token » :
#   kubectl -n crm create secret generic dapr-api-token --from-literal=token="$(openssl rand -hex 32)"
#   kubectl -n crm create secret generic app-api-token --from-literal=token="$(openssl rand -hex 32)"
---
apiVersion: v1
kind: Secret
metadata:
  name: cloudtech-secrets
  namespace: crm
type: Opaque
stringData:
  POSTGRES_PASSWORD: change-me
  JWT_SECRET: change-me
  INTERNAL_API_KEY: change-me
  SMTP_PASSWORD: change-me
---
apiVersion: v1
kind: Secret
metadata:
  name: cloudtech-secrets
  namespace: data
type: Opaque
stringData:
  POSTGRES_PASSWORD: change-me
---
apiVersion: v1
kind: Secret
metadata:
  name: dapr-api-token
  namespace: crm
type: Opaque
stringData:
  token: change-me
---
apiVersion: v1
kind: Secret
metadata:
  name: app-api-token
  namespace: crm
type: Opaque
stringData:
  token: change-me
"""
# ------------------------------------------------------------------ Observabilité
PROM_IMAGE = "prom/prometheus:v2.55.1"


def prometheus() -> list[dict]:
    targets = [f"{svc}-service.{APP_NS}.svc.cluster.local:8000" for svc in SERVICES]
    prom_cfg = {"global": {"scrape_interval": "15s"},
                "scrape_configs": [{"job_name": "cloudtech-services", "metrics_path": "/metrics",
                                    "static_configs": [{"targets": targets}]},
                                   {"job_name": "dapr-sidecars",
                                    "static_configs": [{"targets": [
                                        f"{svc}-service-dapr.{APP_NS}.svc.cluster.local:9090" for svc in SERVICES]}]}]}
    return [
        {"apiVersion": "v1", "kind": "ConfigMap",
         "metadata": {"name": "prometheus-config", "namespace": OBS_NS, "labels": labels("prometheus")},
         "data": {"prometheus.yml": Literal(yaml.safe_dump(prom_cfg, sort_keys=False))}},
        {"apiVersion": "v1", "kind": "Service",
         "metadata": {"name": "prometheus", "namespace": OBS_NS, "labels": labels("prometheus")},
         "spec": {"selector": {"app.kubernetes.io/name": "prometheus"},
                  "ports": [{"name": "http", "port": 9090, "targetPort": "http"}]}},
        {"apiVersion": "apps/v1", "kind": "Deployment",
         "metadata": {"name": "prometheus", "namespace": OBS_NS, "labels": labels("prometheus")},
         "spec": {
             "replicas": 1,
             "selector": {"matchLabels": {"app.kubernetes.io/name": "prometheus"}},
             "template": {
                 "metadata": {"labels": labels("prometheus")},
                 "spec": {
                     "automountServiceAccountToken": False,
                     "securityContext": {"runAsNonRoot": True, "runAsUser": 65534, "runAsGroup": 65534,
                                         "fsGroup": 65534, "seccompProfile": {"type": "RuntimeDefault"}},
                     "containers": [{
                         "name": "prometheus", "image": PROM_IMAGE,
                         "args": ["--config.file=/etc/prometheus/prometheus.yml",
                                  "--storage.tsdb.path=/prometheus",
                                  "--storage.tsdb.retention.time=7d"],
                         "ports": [{"containerPort": 9090, "name": "http"}],
                         "volumeMounts": [{"name": "config", "mountPath": "/etc/prometheus", "readOnly": True},
                                          {"name": "data", "mountPath": "/prometheus"}],
                         "readinessProbe": {"httpGet": {"path": "/-/ready", "port": "http"}, "periodSeconds": 10},
                         "livenessProbe": {"httpGet": {"path": "/-/healthy", "port": "http"}, "periodSeconds": 20},
                         "resources": {"requests": {"cpu": "100m", "memory": "256Mi"},
                                       "limits": {"cpu": "500m", "memory": "1Gi"}},
                         "securityContext": secure_container_context(),
                     }],
                     "volumes": [{"name": "config", "configMap": {"name": "prometheus-config"}},
                                 {"name": "data", "emptyDir": {}}],
                 }},
         }},
    ]

def main() -> None:
    BASE.mkdir(parents=True, exist_ok=True)
    dump(namespaces(), BASE / "00-namespaces.yaml", "Namespaces et comptes de service")
    dump(config_map(), BASE / "10-config.yaml", "Configuration non sensible")
    dump(postgres(), BASE / "20-postgres.yaml", "PostgreSQL (namespace data)")
    dump(redis(), BASE / "21-redis.yaml", "Redis (namespace data)")
    dump(dapr_resources(), BASE / "25-dapr.yaml", "Dapr : configuration, Pub/Sub, état et résilience (namespace crm)")
    dump(microservices(), BASE / "30-services.yaml", "Microservices métier (namespace crm)")
    dump(frontend(), BASE / "40-frontend.yaml", "Frontend et passerelle (namespace crm)")
    dump(ingress(), BASE / "50-ingress.yaml", "Point d'entrée HTTPS")
    dump(network_policies(), BASE / "60-networkpolicies.yaml", "Cloisonnement réseau")
    (ROOT / "k8s" / "secret.example.yaml").write_text(secret_example(), encoding="utf-8")
    images = [f"{IMAGE_PREFIX}-{s}-service" for s in SERVICES] + [f"{IMAGE_PREFIX}-frontend"]
    kust = {
        "apiVersion": "kustomize.config.k8s.io/v1beta1", "kind": "Kustomization",
        "resources": ["00-namespaces.yaml", "10-config.yaml", "20-postgres.yaml", "21-redis.yaml", "25-dapr.yaml",
                      "30-services.yaml", "40-frontend.yaml", "50-ingress.yaml", "60-networkpolicies.yaml",
                      "70-observability.yaml", "80-autoscaling.yaml"],
    }
    kust["images"] = [{"name": f"{IMAGE_PREFIX}/{s.removeprefix(IMAGE_PREFIX + '-')}",
                       "newName": f"ghcr.io/OWNER/{s}", "newTag": TAG} for s in images]
    (BASE / "kustomization.yaml").write_text(
        "# Base Kustomize : kubectl apply -k k8s/base\n"
        "# Remplacer OWNER par le propriétaire du registre GHCR, ou définir newTag via la CI.\n"
        + yaml.safe_dump(kust, sort_keys=False), encoding="utf-8")
    dump(prometheus(), BASE / "70-observability.yaml", "Supervision Prometheus (namespace observability)")
    dump(autoscaling(), BASE / "80-autoscaling.yaml", "Autoscaling du frontend (nécessite metrics-server)")
    print("manifests générés dans", BASE)


if __name__ == "__main__":
    main()
