export type Role = "admin" | "manager" | "technician" | "employee";

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  size: number;
  pages: number;
}

// ------------------------------------------------------------------ Auth
export interface User {
  id: number;
  email: string;
  full_name: string;
  role: Role;
  role_label: string;
  is_active: boolean;
  created_at: string;
  last_login_at: string | null;
}
export interface Me extends User {
  permissions: string[];
}
export interface LoginResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: Me;
}
export interface RoleInfo {
  id: number;
  name: Role;
  label: string;
  description: string;
  permissions: string[];
  user_count: number;
}
export interface Permission {
  code: string;
  description: string;
}
export interface DirectoryEntry {
  id: number;
  full_name: string;
  email: string;
  role: Role;
}

// ------------------------------------------------------------------ Administration
export interface Department {
  id: number;
  code: string;
  name: string;
  description: string;
  head_name: string | null;
  location: string | null;
  is_active: boolean;
  created_at: string;
}
export interface Setting {
  key: string;
  value: unknown;
  label: string;
  category: string;
  updated_at: string;
  updated_by: string | null;
}
export interface AuditEvent {
  id: number;
  ts: string;
  service: string;
  actor_id: number | null;
  actor_email: string;
  action: string;
  entity: string;
  entity_id: string | null;
  details: Record<string, unknown>;
}

// ------------------------------------------------------------------ Employés
export interface Skill {
  id: number;
  name: string;
  category: string;
  level?: number;
}
export type EmployeeStatus = "active" | "on_leave" | "inactive";
export interface Employee {
  id: number;
  user_id: number | null;
  first_name: string;
  last_name: string;
  full_name: string;
  email: string;
  phone: string | null;
  job_title: string;
  department_id: number | null;
  team_id: number | null;
  team_name: string | null;
  hire_date: string | null;
  status: EmployeeStatus;
  created_at: string;
  skills: Skill[];
}
export interface Team {
  id: number;
  name: string;
  description: string;
  department_id: number | null;
  lead_employee_id: number | null;
  lead_name: string | null;
  member_count: number;
}

// ------------------------------------------------------------------ Projets
export type Priority = "low" | "medium" | "high" | "critical";
export type ProjectStatus = "planned" | "active" | "on_hold" | "completed" | "cancelled";
export type TaskStatus = "todo" | "in_progress" | "review" | "done";
export interface Project {
  id: number;
  code: string;
  name: string;
  description: string;
  status: ProjectStatus;
  priority: Priority;
  start_date: string | null;
  due_date: string | null;
  department_id: number | null;
  owner_user_id: number | null;
  owner_name: string | null;
  task_count: number;
  done_count: number;
  member_count: number;
  progress: number;
  overdue: boolean;
  created_at: string;
}
export interface Member {
  project_id: number;
  employee_id: number;
  user_id: number | null;
  member_name: string;
  role: string;
  allocation: number;
  assigned_at: string;
}
export interface Task {
  id: number;
  project_id: number;
  project_code?: string;
  project_name?: string;
  title: string;
  description: string;
  status: TaskStatus;
  priority: Priority;
  due_date: string | null;
  estimate_hours: number | null;
  assignee_employee_id: number | null;
  assignee_user_id: number | null;
  assignee_name: string | null;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
}
export interface ProjectDetail extends Project {
  members: Member[];
  tasks: Task[];
}

// ------------------------------------------------------------------ Supervision
export type ServiceStatus = "up" | "degraded" | "down" | "unknown";
export interface Metric {
  ts: string;
  cpu_percent: number | null;
  memory_percent: number | null;
  latency_ms: number | null;
  available: boolean;
}
export interface MonitoredService {
  id: number;
  name: string;
  type: string;
  endpoint: string;
  environment: string;
  owner_team: string | null;
  status: ServiceStatus;
  cpu_threshold: number;
  memory_threshold: number;
  latency_threshold_ms: number;
  last_check_at: string | null;
  last_metric: Metric | null;
  availability_24h: number | null;
  open_alerts: number;
}
export interface Alert {
  id: number;
  service_id: number;
  service_name: string;
  service_type: string;
  type: string;
  severity: "info" | "warning" | "critical";
  message: string;
  status: "open" | "acknowledged" | "resolved";
  value: number | null;
  incident_id: number | null;
  incident_ref: string | null;
  created_at: string;
  resolved_at: string | null;
}

// ------------------------------------------------------------------ Incidents
export type IncidentStatus = "open" | "in_progress" | "resolved" | "closed";
export interface Sla {
  state: "ok" | "at_risk" | "breached" | "met";
  remaining_minutes: number | null;
  response_breached: boolean;
}
export interface Incident {
  id: number;
  reference: string;
  title: string;
  description: string;
  severity: Priority;
  status: IncidentStatus;
  source: "manual" | "monitoring";
  alert_id: number | null;
  service_name: string | null;
  assignee_user_id: number | null;
  assignee_name: string | null;
  reporter_user_id: number | null;
  reporter_name: string;
  response_due_at: string;
  resolution_due_at: string;
  acknowledged_at: string | null;
  resolved_at: string | null;
  closed_at: string | null;
  resolution_note: string | null;
  created_at: string;
  updated_at: string;
  sla: Sla;
}
export interface IncidentComment {
  id: number;
  incident_id: number;
  author_user_id: number | null;
  author_name: string;
  body: string;
  kind: "comment" | "system";
  created_at: string;
}
export interface IncidentDetail extends Incident {
  comments: IncidentComment[];
}
export interface SlaRule {
  severity: Priority;
  response_minutes: number;
  resolution_minutes: number;
}

// ------------------------------------------------------------------ Notifications
export interface Notification {
  id: number;
  user_id: number;
  category: "incident" | "alert" | "task" | "system";
  level: "info" | "success" | "warning" | "critical";
  title: string;
  message: string;
  link: string | null;
  is_read: boolean;
  created_at: string;
}
export interface Preferences {
  incident: boolean;
  alert: boolean;
  task: boolean;
  system: boolean;
  email_digest: boolean;
}

// ------------------------------------------------------------------ Reporting
export interface Kpis {
  users_active?: number | null;
  employees_total?: number | null;
  teams_total?: number | null;
  projects_active?: number | null;
  projects_total?: number | null;
  projects_late?: number | null;
  tasks_overdue?: number | null;
  tasks_done_last_7d?: number | null;
  incidents_open?: number | null;
  incidents_total?: number | null;
  mttr_minutes?: number | null;
  mtta_minutes?: number | null;
  sla_compliance?: number | null;
  services_total?: number | null;
  services_down?: number | null;
  services_degraded?: number | null;
  availability_24h?: number | null;
  alerts_open?: number | null;
  notifications_unread?: number | null;
}
export interface Overview {
  generated_at: string;
  sources: Record<string, "ok" | "unavailable">;
  kpis: Kpis;
  breakdowns: {
    projects_by_status?: Record<string, number>;
    tasks_by_status?: Record<string, number>;
    incidents_by_status?: Record<string, number>;
    incidents_open_by_severity?: Record<string, number>;
    services_by_status?: Record<string, number>;
    alerts_by_severity?: Record<string, number>;
    employees_by_department?: { department_id: number | null; count: number }[];
    users_by_role?: Record<string, number>;
  };
  series?: {
    incidents_trend_14d: { day: string; created: number; resolved: number }[];
    availability_by_service: { name: string; availability: number; avg_latency_ms: number }[];
  };
  restricted?: boolean;
  cached?: boolean;
}
export interface HistoryPoint extends Kpis {
  day: string;
}
