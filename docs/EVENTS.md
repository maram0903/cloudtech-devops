# Contrats d'événements (Redis Pub/Sub)

Canal unique : **`cloudtech.events`** (variable `EVENTS_CHANNEL`). Enveloppe commune :

```json
{
  "type": "incident.created",
  "source": "incident",
  "ts": "2026-12-12T17:35:00.123+00:00",
  "payload": { }
}
```

Les événements sont des **notifications de faits accomplis** : l'émetteur a déjà persisté ses données avant de
publier. Un consommateur indisponible ne bloque jamais l'émetteur (Pub/Sub « fire and forget ») ; les données
de référence restent consultables par API.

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
| `reporting:overview` | reporting | cache de la vue consolidée | 20 s |
| `monitoring:pinned:<id>` | monitoring | maintient un scénario simulé (le simulateur ne l'écrase pas) | 1 h |

Configuration : `infra/redis/redis.conf` — persistance AOF (`appendfsync everysec`) pour conserver la liste de
révocation lors d'un redémarrage, `maxmemory 128mb` avec éviction des seules clés à TTL.
