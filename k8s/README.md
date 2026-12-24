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
| `base/40-frontend.yaml` | Frontend et passerelle Nginx (2 réplicas) |
| `base/50-ingress.yaml` | Point d'entrée HTTPS unique |
| `base/60-networkpolicies.yaml` | Refus par défaut dans `crm`, sidecars joignables entre microservices seulement, PostgreSQL/Redis depuis `crm` seulement |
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

## Prérequis du cluster

- Dapr 1.19 (`dapr init -k`).
- Un contrôleur Ingress NGINX (`ingressClassName: nginx`) et un certificat TLS `cloudtech-tls`.
- Un DNS `kube-dns.kube-system.svc.cluster.local` (nécessaire au resolver de la passerelle).
- Une StorageClass par défaut pour les PVC PostgreSQL et Redis.
- Un serveur SMTP joignable (`SMTP_HOST` dans `base/10-config.yaml`).

## Limites connues (prototype académique)

- Pas de HorizontalPodAutoscaler ni de PodDisruptionBudget : à ajouter avant une vraie mise en production.
- PostgreSQL et Redis tournent dans le cluster : en production, utiliser un service managé avec sauvegardes.
- Pas de contrôle d'accès Dapr (ACL) entre services : `/internal/*` reste protégé par `INTERNAL_API_KEY`.
- Pas de Helm : la base Kustomize suffit à la démonstration (CDC §14.1 accepte l'un ou l'autre).
