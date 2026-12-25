# Annexe — Commandes Docker et Kubernetes

Commandes utilisées pour construire, lancer et vérifier CloudTech 360. À exécuter à la racine du dépôt.

## Docker

### Images

| Commande | Rôle |
|---|---|
| `docker compose build` | Construire les 9 images (8 microservices et le frontend) |
| `docker images "cloudtech360/*"` | Lister les images construites |
| `docker pull <image>` | Télécharger une image |
| `docker tag <source> <cible>` | Donner un autre nom à une image |

### Cycle de vie

| Commande | Rôle |
|---|---|
| `docker compose up -d` | Démarrer la plateforme en arrière-plan |
| `docker compose up --build -d` | Reconstruire les images, puis démarrer |
| `docker compose stop` | Arrêter les conteneurs sans les supprimer |
| `docker compose stop <service>` | Arrêter un seul service, par exemple `project-service` |
| `docker compose start <service>` | Le redémarrer |
| `docker compose down` | Supprimer les conteneurs, conserver les données |
| `docker compose down -v` | Supprimer aussi les volumes : **les données sont perdues** |

### Contrôle

| Commande | Rôle |
|---|---|
| `docker compose ps` | État et santé des conteneurs |
| `docker compose logs -f <service>` | Suivre les journaux d'un service |
| `docker compose logs -f <service>-dapr` | Suivre les journaux de son sidecar Dapr |
| `docker stats` | Processeur et mémoire de chaque conteneur |
| `docker compose --profile observability up -d` | Démarrer aussi Prometheus |

## Kubernetes

L'application est dans le namespace `crm`. Installation complète : [k8s/README.md](../k8s/README.md).

### Installation

| Commande | Rôle |
|---|---|
| `dapr init -k --runtime-version 1.19.3 --wait` | Installer Dapr sur le cluster |
| `kubectl apply -k k8s/metrics-server` | Installer la mesure du processeur (cluster local) |
| `kubectl apply -k k8s/overlays/local` | Déployer la plateforme |
| `kubectl -n crm port-forward svc/frontend 3000:8080` | Ouvrir l'application sur http://localhost:3000 |

### Contrôle

| Commande | Rôle |
|---|---|
| `kubectl get nodes` | Nœuds du cluster |
| `kubectl -n crm get pods` | Pods de l'application (`2/2` : service et sidecar Dapr) |
| `kubectl -n crm get components.dapr.io` | Composants Dapr |
| `kubectl top pods -n crm` | Processeur et mémoire de chaque pod |
| `kubectl -n crm describe pod <pod>` | Détail d'un pod et de ses événements |

### Disponibilité et montée en charge

| Commande | Rôle |
|---|---|
| `kubectl -n crm scale deployment/<service> --replicas=0` | Arrêter un service |
| `kubectl -n crm scale deployment/<service> --replicas=1` | Le relancer |
| `kubectl -n crm delete pod -l app.kubernetes.io/name=<service>` | Supprimer un pod : Kubernetes le recrée |
| `kubectl apply -f k8s/load-test/charge.yaml` | Installer le test de charge, à l'arrêt |
| `kubectl scale deployment/charge --replicas=1` | Lancer la charge (`--replicas=0` pour l'arrêter) |
| `kubectl -n crm get hpa frontend -w` | Suivre l'autoscaling du frontend |
