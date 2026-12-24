import { useEffect, useState } from "react";
import { Lock, Save, ShieldCheck } from "lucide-react";
import { authApi } from "@/api";
import { useAuth } from "@/auth/AuthContext";
import { useAsync } from "@/hooks/useAsync";
import { Badge, Button, Card, ErrorBox, Loading, useToast } from "@/components/ui";
import type { RoleInfo } from "@/types";

/** Matrice rôles × permissions (RBAC), modifiable pour les rôles non administrateurs. */
export default function RolesTab() {
  const { can } = useAuth();
  const toast = useToast();
  const roles = useAsync(() => authApi.roles(), []);
  const perms = useAsync(() => authApi.permissions(), []);
  const [draft, setDraft] = useState<Record<number, Set<string>>>({});
  const [saving, setSaving] = useState<number | null>(null);
  const editable = can("roles:manage");

  useEffect(() => {
    if (roles.data) setDraft(Object.fromEntries(roles.data.map((r) => [r.id, new Set(r.permissions)])));
  }, [roles.data]);

  if (roles.loading || perms.loading) return <Loading />;
  if (roles.error || perms.error) return <ErrorBox error={roles.error ?? perms.error} onRetry={roles.reload} />;

  const toggle = (role: RoleInfo, code: string) => {
    if (!editable || role.name === "admin") return;
    setDraft((d) => {
      const next = new Set(d[role.id]);
      if (next.has(code)) next.delete(code); else next.add(code);
      return { ...d, [role.id]: next };
    });
  };
  const dirty = (r: RoleInfo) => {
    const a = draft[r.id];
    return !!a && (a.size !== r.permissions.length || r.permissions.some((p) => !a.has(p)));
  };

  return (
    <div className="stack">
      <div className="grid grid-4">
        {roles.data!.map((r) => (
          <Card key={r.id}>
            <div className="row-between">
              <Badge tone={r.name === "admin" ? "violet" : "teal"}>{r.label}</Badge>
              <span className="muted" style={{ fontSize: 12 }}>{r.user_count} compte(s)</span>
            </div>
            <p className="muted" style={{ fontSize: 12.5, margin: "12px 0" }}>{r.description}</p>
            <div className="row-between">
              <b style={{ fontSize: 13 }}>{draft[r.id]?.size ?? r.permissions.length} permissions</b>
              {r.name === "admin" ? <Lock size={15} className="faint" /> : dirty(r) && (
                <Button size="sm" variant="primary" icon={<Save size={14} />} loading={saving === r.id}
                  onClick={async () => {
                    setSaving(r.id);
                    try {
                      await authApi.setRolePermissions(r.id, [...draft[r.id]]);
                      toast.success(`Permissions du rôle « ${r.label} » enregistrées`);
                      roles.reload();
                    } catch (e) { toast.error(e); }
                    setSaving(null);
                  }}>Enregistrer</Button>
              )}
            </div>
          </Card>
        ))}
      </div>

      <Card title="Matrice des permissions" icon={<ShieldCheck size={18} />} flush
        subtitle={editable ? "Cliquez sur une case pour accorder ou retirer une permission. Les changements s'appliquent à la prochaine connexion." : undefined}>
        <div className="table-wrap" style={{ marginTop: 16 }}>
          <table className="table">
            <thead><tr><th>Permission</th>{roles.data!.map((r) => <th key={r.id} style={{ textAlign: "center" }}>{r.label}</th>)}</tr></thead>
            <tbody>
              {perms.data!.map((p) => (
                <tr key={p.code}>
                  <td><div className="cell-main mono">{p.code}</div><div className="cell-sub">{p.description}</div></td>
                  {roles.data!.map((r) => (
                    <td key={r.id} style={{ textAlign: "center" }}>
                      <input type="checkbox" checked={draft[r.id]?.has(p.code) ?? false}
                        disabled={!editable || r.name === "admin"} onChange={() => toggle(r, p.code)}
                        style={{ accentColor: "var(--teal)", width: 17, height: 17, cursor: editable && r.name !== "admin" ? "pointer" : "default" }} />
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
