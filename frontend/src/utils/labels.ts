/** Libellés français et couleurs des badges pour toutes les énumérations métier. */
type Tone = "teal" | "success" | "warning" | "danger" | "info" | "violet" | "";

export interface Label {
  label: string;
  tone: Tone;
}

const L = (label: string, tone: Tone = ""): Label => ({ label, tone });

export const ROLE: Record<string, Label> = {
  admin: L("Administrateur", "violet"),
  manager: L("Manager", "info"),
  technician: L("Technicien IT", "teal"),
  employee: L("Employé", ""),
};

export const PRIORITY: Record<string, Label> = {
  low: L("Basse", ""),
  medium: L("Moyenne", "info"),
  high: L("Haute", "warning"),
  critical: L("Critique", "danger"),
};

export const PROJECT_STATUS: Record<string, Label> = {
  planned: L("Planifié", "info"),
  active: L("Actif", "teal"),
  on_hold: L("En pause", "warning"),
  completed: L("Terminé", "success"),
  cancelled: L("Annulé", ""),
};

export const TASK_STATUS: Record<string, Label> = {
  todo: L("À faire", ""),
  in_progress: L("En cours", "teal"),
  review: L("En revue", "violet"),
  done: L("Terminée", "success"),
};

export const INCIDENT_STATUS: Record<string, Label> = {
  open: L("Ouvert", "danger"),
  in_progress: L("En cours", "teal"),
  resolved: L("Résolu", "success"),
  closed: L("Clôturé", ""),
};

export const SLA_STATE: Record<string, Label> = {
  ok: L("Dans les délais", "success"),
  at_risk: L("À risque", "warning"),
  breached: L("SLA dépassé", "danger"),
  met: L("SLA respecté", "success"),
};

export const SERVICE_STATUS: Record<string, Label> = {
  up: L("Opérationnel", "success"),
  degraded: L("Dégradé", "warning"),
  down: L("Indisponible", "danger"),
  unknown: L("Inconnu", ""),
};

export const ALERT_SEVERITY: Record<string, Label> = {
  info: L("Info", "info"),
  warning: L("Avertissement", "warning"),
  critical: L("Critique", "danger"),
};

export const ALERT_STATUS: Record<string, Label> = {
  open: L("Ouverte", "danger"),
  acknowledged: L("Acquittée", "warning"),
  resolved: L("Résolue", "success"),
};

export const EMPLOYEE_STATUS: Record<string, Label> = {
  active: L("Actif", "success"),
  on_leave: L("En congé", "warning"),
  inactive: L("Inactif", ""),
};

export const SERVICE_TYPE: Record<string, string> = {
  api: "API", web: "Web", database: "Base de données", cache: "Cache", network: "Réseau",
  storage: "Stockage", queue: "File de messages",
};

export const ALERT_TYPE: Record<string, string> = {
  SERVICE_DOWN: "Service indisponible",
  HIGH_LATENCY: "Latence élevée",
  HIGH_CPU: "CPU élevé",
  HIGH_MEMORY: "Mémoire élevée",
};

export const SERVICE_NAMES: Record<string, string> = {
  auth: "Auth", admin: "Administration", employee: "Employés", project: "Projets", monitoring: "Supervision",
  incident: "Incidents", notification: "Notifications", reporting: "Reporting",
};

export const options = (map: Record<string, Label>) =>
  Object.entries(map).map(([value, { label }]) => ({ value, label }));
