/** Services frontend : un module par microservice, tous adossés à la couche http. */
import { http } from "./http";
import type {
  Alert, AuditEvent, Department, DirectoryEntry, Employee, HistoryPoint, Incident, IncidentComment, IncidentDetail,
  LoginResponse, Me, Member, Metric, MonitoredService, Notification, Overview, Page, Permission, Preferences, Project,
  ProjectDetail, RoleInfo, Setting, Skill, SlaRule, Task, Team, User,
} from "@/types";

type Q = Record<string, string | number | boolean | null | undefined>;

export const authApi = {
  login: (email: string, password: string) => http.post<LoginResponse>("auth", "/login", { email, password }),
  logout: () => http.post<void>("auth", "/logout"),
  me: () => http.get<Me>("auth", "/me"),
  users: (q: Q) => http.get<Page<User>>("auth", "/users", q),
  directory: (role?: string) => http.get<DirectoryEntry[]>("auth", "/users/directory", { role }),
  createUser: (body: unknown) => http.post<User>("auth", "/users", body),
  updateUser: (id: number, body: unknown) => http.patch<User>("auth", `/users/${id}`, body),
  deactivateUser: (id: number) => http.del("auth", `/users/${id}`),
  roles: () => http.get<RoleInfo[]>("auth", "/roles"),
  permissions: () => http.get<Permission[]>("auth", "/permissions"),
  setRolePermissions: (id: number, permissions: string[]) =>
    http.put<RoleInfo>("auth", `/roles/${id}/permissions`, { permissions }),
};

export const adminApi = {
  departments: (includeInactive = false) =>
    http.get<Department[]>("admin", "/departments", { include_inactive: includeInactive }),
  createDepartment: (body: unknown) => http.post<Department>("admin", "/departments", body),
  updateDepartment: (id: number, body: unknown) => http.patch<Department>("admin", `/departments/${id}`, body),
  archiveDepartment: (id: number) => http.del("admin", `/departments/${id}`),
  settings: () => http.get<Setting[]>("admin", "/settings"),
  updateSetting: (key: string, value: unknown) => http.put<Setting>("admin", `/settings/${key}`, { value }),
  audit: (q: Q) => http.get<Page<AuditEvent>>("admin", "/audit", q),
};

export const employeeApi = {
  list: (q: Q) => http.get<Page<Employee>>("employee", "/employees", q),
  me: () => http.get<Employee>("employee", "/employees/me"),
  get: (id: number) => http.get<Employee>("employee", `/employees/${id}`),
  create: (body: unknown) => http.post<Employee>("employee", "/employees", body),
  update: (id: number, body: unknown) => http.patch<Employee>("employee", `/employees/${id}`, body),
  setSkills: (id: number, skills: { skill_id: number; level: number }[]) =>
    http.put<Employee>("employee", `/employees/${id}/skills`, skills),
  teams: () => http.get<Team[]>("employee", "/teams"),
  createTeam: (body: unknown) => http.post<Team>("employee", "/teams", body),
  updateTeam: (id: number, body: unknown) => http.patch<Team>("employee", `/teams/${id}`, body),
  skills: () => http.get<Skill[]>("employee", "/skills"),
  createSkill: (body: unknown) => http.post<Skill>("employee", "/skills", body),
};

export const projectApi = {
  list: (q: Q) => http.get<Page<Project>>("project", "/projects", q),
  get: (id: number) => http.get<ProjectDetail>("project", `/projects/${id}`),
  create: (body: unknown) => http.post<Project>("project", "/projects", body),
  update: (id: number, body: unknown) => http.patch<Project>("project", `/projects/${id}`, body),
  cancel: (id: number) => http.del("project", `/projects/${id}`),
  addMember: (id: number, body: unknown) => http.post<Member[]>("project", `/projects/${id}/members`, body),
  removeMember: (id: number, employeeId: number) => http.del("project", `/projects/${id}/members/${employeeId}`),
  createTask: (projectId: number, body: unknown) => http.post<Task>("project", `/projects/${projectId}/tasks`, body),
  updateTask: (id: number, body: unknown) => http.patch<Task>("project", `/tasks/${id}`, body),
  deleteTask: (id: number) => http.del("project", `/tasks/${id}`),
  myTasks: (includeDone = false) => http.get<Task[]>("project", "/tasks/mine", { include_done: includeDone }),
};

export const monitoringApi = {
  services: (q?: Q) => http.get<MonitoredService[]>("monitoring", "/services", q),
  service: (id: number) => http.get<MonitoredService>("monitoring", `/services/${id}`),
  createService: (body: unknown) => http.post<MonitoredService>("monitoring", "/services", body),
  updateService: (id: number, body: unknown) => http.patch<MonitoredService>("monitoring", `/services/${id}`, body),
  metrics: (id: number, hours = 6) => http.get<Metric[]>("monitoring", `/services/${id}/metrics`, { hours }),
  pushMetric: (id: number, body: unknown) => http.post("monitoring", `/services/${id}/metrics`, body),
  simulate: (id: number, scenario: string) =>
    http.post<{ service: MonitoredService; new_alerts: Alert[] }>("monitoring", `/services/${id}/simulate`, { scenario }),
  alerts: (q: Q) => http.get<Page<Alert>>("monitoring", "/alerts", q),
  updateAlert: (id: number, status: "acknowledged" | "resolved") =>
    http.patch<Alert>("monitoring", `/alerts/${id}`, { status }),
};

export const incidentApi = {
  list: (q: Q) => http.get<Page<Incident>>("incident", "/incidents", q),
  get: (id: number) => http.get<IncidentDetail>("incident", `/incidents/${id}`),
  create: (body: unknown) => http.post<Incident>("incident", "/incidents", body),
  update: (id: number, body: unknown) => http.patch<Incident>("incident", `/incidents/${id}`, body),
  setStatus: (id: number, status: string, note?: string) =>
    http.post<IncidentDetail>("incident", `/incidents/${id}/status`, { status, note }),
  assign: (id: number, userId?: number | null) =>
    http.post<IncidentDetail>("incident", `/incidents/${id}/assign`, { user_id: userId ?? null }),
  comment: (id: number, body: string) => http.post<IncidentComment>("incident", `/incidents/${id}/comments`, { body }),
  slaRules: () => http.get<SlaRule[]>("incident", "/sla-rules"),
  updateSla: (severity: string, body: unknown) => http.put<SlaRule>("incident", `/sla-rules/${severity}`, body),
};

export const notificationApi = {
  list: (q: Q) => http.get<Page<Notification>>("notification", "/notifications", q),
  unreadCount: () => http.get<{ unread: number }>("notification", "/notifications/unread-count"),
  markRead: (id: number) => http.post<Notification>("notification", `/notifications/${id}/read`),
  markAllRead: () => http.post<{ updated: number }>("notification", "/notifications/read-all"),
  preferences: () => http.get<Preferences>("notification", "/preferences"),
  savePreferences: (body: Preferences) => http.put<Preferences>("notification", "/preferences", body),
  broadcast: (body: unknown) => http.post<{ recipients: number }>("notification", "/broadcast", body),
};

export const reportingApi = {
  overview: (refresh = false) => http.get<Overview>("reporting", "/overview", { refresh }),
  history: (days = 30) => http.get<HistoryPoint[]>("reporting", "/history", { days }),
  snapshot: () => http.post("reporting", "/snapshots"),
};
