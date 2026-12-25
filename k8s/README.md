# Déploiement Kubernetes — CloudTech 360

Manifests de base (CDC §5.2) : namespaces `crm` (applicatif), `data` (PostgreSQL, Redis) et
`observability` (Prometheus), Ingress HTTPS, NetworkPolicies, probes, requests/limits, SecurityContext non-root.

## Structure

| Fichier | Contenu |
|---|---|
| `base/00-namespaces.yaml` | Namespaces et comptes de service sans accès à l'API Kubernetes |
| `base/10-config.yaml` | Configuration non sensible (ConfigMap `cloudtech-config`) |
| `base/20-postgres.yaml` | PostgreSQL 16 (StatefulSet + PVC 10 Gi) et schémas initiaux |
| `base/21-redis.yaml` | Redis 7 (StatefulSet + PVC, persistance AOF) |
| `base/25-dapr.yaml` | Dapr : Pub/Sub, state store, résilience, configuration des sidecars |
| `base/30-services.yaml` | Les 8 microservices : Deployment + Service |
| `base/40-frontend.yaml` | Frontend et passerelle Nginx |
| `base/50-ingress.yaml` | Point d'entrée HTTPS unique |
| `base/60-networkpolicies.yaml` | Refus par défaut dans `crm`, sidecars joignables entre microservices seulement, PostgreSQL/Redis depuis `crm` seulement |
| `base/80-autoscaling.yaml` | Autoscaling du frontend : 2 à 6 pods selon le CPU |
| `metrics-server/` | Mesure du CPU pour un cluster local (Docker Desktop, kind) |
| `demo/charge.yaml` | Générateur de charge pour montrer l'autoscaling |
| `secret.example.yaml` | Modèle de secrets (ne pas committer de vraies valeurs) |
| `tools/generate_base.py` | Génère les fichiers ci-dessus à partir de `infra/` et `frontend/nginx/` |

Les fichiers `base/*.yaml` sont **générés** : modifier `tools/generate_base.py` puis relancer
`python k8s/tools/generate_base.py`.

## Déploiement

```bash
# 0. Dapr sur le cluster, AVANT l'application (CRD et injecteur de sidecars). CLI : https://docs.dapr.io/getting-started/install-dapr-cli/
dapr init -k --runtime-version 1.19.3 --wait

# 1. Namespaces, puis secrets (valeurs réelles, jamais dans Git)
kubectl apply -f k8s/base/00-namespaces.yaml
kubectl -n crm create secret generic cloudtech-secrets \
  --from-literal=POSTGRES_PASSWORD="$(openssl rand -base64 24)" \
  --from-literal=JWT_SECRET="$(openssl rand -base64 48)" \
  --from-literal=INTERNAL_API_KEY="$(openssl rand -base64 32)" \
  --from-literal=SMTP_PASSWORD="<mot de passe SMTP>"
kubectl -n data create secret generic cloudtech-secrets --from-literal=POSTGRES_PASSWORD="<même valeur>"
# Jetons Dapr : application → sidecar, puis sidecar → application
kubectl -n crm create secret generic dapr-api-token --from-literal=token="$(openssl rand -hex 32)"
kubectl -n crm create secret generic app-api-token --from-literal=token="$(openssl rand -hex 32)"

# 2. Registre des images (remplacer OWNER et le tag)
cd k8s/base && kustomize edit set image cloudtech360/auth-service=ghcr.io/<owner>/cloudtech360-auth-service:<tag> && cd -

# 3. Déploiement
kubectl apply -k k8s/base
kubectl -n crm get pods -w
```

Les pods des microservices doivent afficher `2/2` (application + sidecar). `1/1` signifie que Dapr a été installé après
l'application : `kubectl -n crm rollout restart deployment`.

Lors d'une mise à jour, l'ancien pod reste 45 s en `Terminating` : il continue de répondre pendant que les autres
sidecars apprennent la nouvelle adresse. C'est voulu, sinon les appels échouent pendant une vingtaine de secondes.

## Démonstrations

Sur un cluster local, ouvrir l'application avec `kubectl -n crm port-forward svc/frontend 3000:8080`.

**Panne réelle → incident automatique**

```bash
kubectl -n crm scale deployment/project-service --replicas=0   # Supervision puis Incidents
kubectl -n crm scale deployment/project-service --replicas=1
```

**Dapr : aucun événement perdu**

```bash
kubectl -n crm scale deployment/notification-service --replicas=0
# Supervision → Bus RabbitMQ → Panne totale : l'incident est créé, la notification attend dans Redis
kubectl -n crm scale deployment/notification-service --replicas=1   # la notification est livrée au retour
```

**Auto-réparation**

```bash
kubectl -n crm delete pod -l app.kubernetes.io/name=auth-service --wait=false
kubectl -n crm get pods -w
```

**Autoscaling sous charge**

```bash
kubectl apply -k k8s/metrics-server                  # une seule fois, cluster local uniquement
kubectl apply -f k8s/demo/charge.yaml                # créé à l'arrêt (0 pod)
kubectl scale deployment/charge --replicas=1         # la charge commence
kubectl -n crm get hpa frontend -w                   # REPLICAS monte de 2 vers 6
kubectl scale deployment/charge --replicas=0         # la charge s'arrête, retour à 2
```

## Prérequis du cluster

- Dapr 1.19 (`dapr init -k`).
- metrics-server pour l'autoscaling. Sur un cluster local : `kubectl apply -k k8s/metrics-server`.
- Un contrôleur Ingress NGINX (`ingressClassName: nginx`) et un certificat TLS `cloudtech-tls`.
- Un DNS `kube-dns.kube-system.svc.cluster.local` (nécessaire au resolver de la passerelle).
- Une StorageClass par défaut pour les PVC PostgreSQL et Redis.
- Un serveur SMTP joignable (`SMTP_HOST` dans `base/10-config.yaml`).

## Limites connues (prototype académique)

- L'autoscaling porte sur le frontend ; les microservices gardent un pod chacun.
- PostgreSQL et Redis tournent dans le cluster, en une seule instance.
- Pas de contrôle d'accès Dapr (ACL) entre services : `/internal/*` reste protégé par `INTERNAL_API_KEY`.
- Pas de Helm : la base Kustomize suffit à la démonstration (CDC §14.1 accepte l'un ou l'autre).
