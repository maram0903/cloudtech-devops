# Contrats d'événements (Dapr Pub/Sub)

Chaque type d'événement a son topic : **`cloudtech.<type>`** (ex. `cloudtech.incident.created`), sur le composant
Dapr `cloudtech-pubsub` (Redis Streams). Enveloppe commune, transportée dans le champ `data` d'un CloudEvent :

```json
{
  "eventId": "uuid unique",
  "type": "incident.created",
  "version": 1,
  "source": "incident",
  "timestamp": "2026-12-12T17:35:00.123+00:00",
  "ts": "2026-12-12T17:35:00.123+00:00",
  "correlationId": "identifiant de la requête d'origine",
  "payload": { }
}
```

Les événements sont des **notifications de faits accomplis** : l'émetteur a déjà persisté ses données avant de
publier. Un consommateur indisponible ne bloque jamais l'émetteur.

## Garanties de livraison

- **Au moins une fois** : l'événement reste dans le topic tant que le consommateur ne l'a pas acquitté. Un service
  arrêté, ou dont la base est indisponible (`/health` en erreur), reprend là où il s'était arrêté.
- **Reprises** : gestionnaire en erreur → nouvelle tentative toutes les 5 s, 10 fois (`infra/dapr/resources/resiliency.yaml`).
- **Rebut** : ensuite, ou si le message est inexploitable, il part dans le topic `cloudtech.deadletter`
  (`docker compose exec redis redis-cli XRANGE cloudtech.deadletter - +`).
- **Doublons** : écartés par le consommateur grâce à `eventId` (table `processed_events`).
- **Limite** : si le sidecar de l'émetteur est injoignable, la publication est tentée 3 fois puis abandonnée (journalisée).

Avec `DAPR_ENABLED=false` (développement sans Docker), un canal Redis Pub/Sub unique `cloudtech.events` est utilisé,
sans reprise ni persistance.

## Types d'événements

| Type | Émetteur | Consommateur(s) | Payload |
|---|---|---|---|
| `audit` | tous | admin | `actor_id`, `actor_email`, `action`, `entity`, `entity_id`, `details` |
| `alert.created` | monitoring | notification | `alert_id`, `service_name`, `severity`, `type`, `message`, `incident_ref` |
| `incident.created` | incident | notification | `incident_id`, `reference`, `title`, `severity`, `source`, `exclude_user_id?` |
| `incident.assigned` | incident | notification | `incident_id`, `reference`, `title`, `user_id`, `assigned_by` |
| `incident.status_changed` | incident | notification | `incident_id`, `reference`, `title`, `status`, `notify_user_ids[]` |
| `task.assigned` | project | notification | `user_id`, `task_id`, `title`, `project_id`, `assigned_by` |

## Règles de distribution des notifications

| Événement | Destinataires | Niveau |
|---|---|---|
| `incident.created` | tous les techniciens actifs (sauf l'auteur) | selon la sévérité |
| `incident.assigned` | le technicien assigné | warning |
| `incident.status_changed` | déclarant et assigné (sauf l'auteur du changement) | success si résolu/clôturé |
| `alert.created` | tous les techniciens actifs | selon la sévérité |
| `task.assigned` | l'employé assigné (s'il a un compte) | info |

Chaque utilisateur peut désactiver une catégorie (incident, alerte, tâche, système) dans ses préférences.

## Autres usages de Redis

| Clé | Service | Rôle | TTL |
|---|---|---|---|
| `auth:revoked:<jti>` | auth (écriture), tous (lecture) | jetons révoqués à la déconnexion | durée de vie restante du JWT |
| `reporting-service\|\|reporting:overview` | reporting (state store Dapr) | cache de la vue consolidée | 20 s |
| `monitoring-service\|\|monitoring:pinned:<id>` | monitoring (state store Dapr) | maintient un scénario simulé (le simulateur ne l'écrase pas) | 1 h |

Configuration : `infra/redis/redis.conf` — persistance AOF (`appendfsync everysec`) pour conserver la liste de
révocation lors d'un redémarrage, `maxmemory 128mb` avec éviction des seules clés à TTL.
