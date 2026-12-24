import { Activity, BarChart3, Bell, Briefcase, FolderKanban, LayoutDashboard, Settings2, Siren, UserRound,
  type LucideIcon } from "lucide-react";

export interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  /** Au moins une de ces permissions (vide = tout utilisateur connecté). */
  anyOf?: string[];
}

export const NAV_MAIN: NavItem[] = [
  { to: "/", label: "Tableau de bord", icon: LayoutDashboard },
  { to: "/mon-espace", label: "Mon espace", icon: UserRound },
  { to: "/administration", label: "Administration", icon: Settings2,
    anyOf: ["users:read", "departments:manage", "audit:read", "settings:manage"] },
  { to: "/employes", label: "Employés", icon: Briefcase, anyOf: ["employees:read"] },
  { to: "/projets", label: "Projets", icon: FolderKanban, anyOf: ["projects:read"] },
];

export const NAV_OPS: NavItem[] = [
  { to: "/supervision", label: "Supervision", icon: Activity, anyOf: ["monitoring:read"] },
  { to: "/incidents", label: "Incidents", icon: Siren, anyOf: ["incidents:read"] },
  { to: "/notifications", label: "Notifications", icon: Bell, anyOf: ["notifications:read"] },
  { to: "/rapports", label: "Rapports", icon: BarChart3, anyOf: ["reports:read"] },
];
