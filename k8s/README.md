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
| `base/30-services.yaml` | Les 8 microservices : Deployment + Service |
| `base/40-frontend.yaml` | Frontend et passerelle Nginx (2 réplicas) |
| `base/50-ingress.yaml` | Point d'entrée HTTPS unique |
| `base/60-networkpolicies.yaml` | Refus par défaut dans `crm`, PostgreSQL/Redis accessibles depuis `crm` seulement |
| `secret.example.yaml` | Modèle de secrets (ne pas committer de vraies valeurs) |
| `tools/generate_base.py` | Génère les fichiers ci-dessus à partir de `infra/` et `frontend/nginx/` |

Les fichiers `base/*.yaml` sont **générés** : modifier `tools/generate_base.py` puis relancer
`python k8s/tools/generate_base.py`.

## Déploiement

```bash
# 1. Namespaces, puis secrets (valeurs réelles, jamais dans Git)
kubectl apply -f k8s/base/00-namespaces.yaml
kubectl -n crm create secret generic cloudtech-secrets \
  --from-literal=POSTGRES_PASSWORD="$(openssl rand -base64 24)" \
  --from-literal=JWT_SECRET="$(openssl rand -base64 48)" \
  --from-literal=INTERNAL_API_KEY="$(openssl rand -base64 32)" \
  --from-literal=SMTP_PASSWORD="<mot de passe SMTP>"
kubectl -n data create secret generic cloudtech-secrets --from-literal=POSTGRES_PASSWORD="<même valeur>"

# 2. Registre des images (remplacer OWNER et le tag)
cd k8s/base && kustomize edit set image cloudtech360/auth-service=ghcr.io/<owner>/cloudtech360-auth-service:<tag> && cd -

# 3. Déploiement
kubectl apply -k k8s/base
kubectl -n crm get pods -w
```

## Prérequis du cluster

- Un contrôleur Ingress NGINX (`ingressClassName: nginx`) et un certificat TLS `cloudtech-tls`.
- Un DNS `kube-dns.kube-system.svc.cluster.local` (nécessaire au resolver de la passerelle).
- Une StorageClass par défaut pour les PVC PostgreSQL et Redis.
- Un serveur SMTP joignable (`SMTP_HOST` dans `base/10-config.yaml`).

## Limites connues (prototype académique)

- Pas de HorizontalPodAutoscaler ni de PodDisruptionBudget : à ajouter avant une vraie mise en production.
- PostgreSQL et Redis tournent dans le cluster : en production, utiliser un service managé avec sauvegardes.
- Les manifests ne contiennent pas Dapr (le bus est Redis Pub/Sub, cf. documentation d'architecture).
- Pas de Helm : la base Kustomize suffit à la démonstration (CDC §14.1 accepte l'un ou l'autre).
