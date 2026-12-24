import { useSearchParams } from "react-router-dom";
import { Building2, History, KeyRound, SlidersHorizontal, Users } from "lucide-react";
import { useAuth } from "@/auth/AuthContext";
import { PageHeader, Tabs } from "@/components/ui";
import AuditTab from "./AuditTab";
import DepartmentsTab from "./DepartmentsTab";
import RolesTab from "./RolesTab";
import SettingsTab from "./SettingsTab";
import UsersTab from "./UsersTab";

type Tab = "users" | "roles" | "departments" | "settings" | "audit";

export default function AdminPage() {
  const { can } = useAuth();
  const [params, setParams] = useSearchParams();
  const items = [
    { value: "users" as Tab, label: "Utilisateurs", icon: <Users size={15} />, hidden: !can("users:read") },
    { value: "roles" as Tab, label: "Rôles & permissions", icon: <KeyRound size={15} />, hidden: !can("users:read") },
    { value: "departments" as Tab, label: "Départements", icon: <Building2 size={15} />, hidden: !can("departments:read") },
    { value: "settings" as Tab, label: "Paramètres", icon: <SlidersHorizontal size={15} />, hidden: !can("departments:read") },
    { value: "audit" as Tab, label: "Journal d'audit", icon: <History size={15} />, hidden: !can("audit:read") },
  ];
  const visible = items.filter((i) => !i.hidden);
  const requested = params.get("tab") as Tab | null;
  const tab = visible.find((i) => i.value === requested)?.value ?? visible[0]?.value ?? "departments";

  return (
    <>
      <PageHeader eyebrow="Espace administration" title="Administration" accent="de la plateforme"
        description="Comptes, rôles et permissions, départements, paramètres généraux et traçabilité." />
      <div style={{ marginBottom: 22 }}>
        <Tabs value={tab} onChange={(v) => setParams({ tab: v })} items={items} />
      </div>
      <div className="fade-up" key={tab}>
        {tab === "users" && <UsersTab />}
        {tab === "roles" && <RolesTab />}
        {tab === "departments" && <DepartmentsTab />}
        {tab === "settings" && <SettingsTab />}
        {tab === "audit" && <AuditTab />}
      </div>
    </>
  );
}
