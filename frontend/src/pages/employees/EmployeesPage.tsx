import { useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Briefcase, Mail, Pencil, Phone, Plus, Search, Users } from "lucide-react";
import { adminApi, employeeApi } from "@/api";
import { useAuth } from "@/auth/AuthContext";
import { useAsync, useDebounce } from "@/hooks/useAsync";
import { Avatar, Badge, Button, EmptyState, ErrorBox, Input, LabelBadge, Loading, Modal, PageHeader, Pagination,
  Select, Tabs } from "@/components/ui";
import type { Employee } from "@/types";
import { EMPLOYEE_STATUS, options } from "@/utils/labels";
import { fmtDate } from "@/utils/format";
import { EmployeeForm } from "./EmployeeForm";
import TeamsTab from "./TeamsTab";

function EmployeeDetail({ e, depName, onClose, onEdit }: { e: Employee; depName: string; onClose: () => void; onEdit?: () => void }) {
  return (
    <Modal open onClose={onClose} title={e.full_name} subtitle={e.job_title}
      footer={onEdit && <Button variant="primary" icon={<Pencil size={15} />} onClick={onEdit}>Modifier</Button>}>
      <div className="row" style={{ gap: 18, marginBottom: 20 }}>
        <Avatar size="lg" name={e.full_name} />
        <div className="stack-sm">
          <span className="row" style={{ gap: 8 }}><Mail size={14} className="accent" />{e.email}</span>
          <span className="row" style={{ gap: 8 }}><Phone size={14} className="accent" />{e.phone ?? "—"}</span>
          <LabelBadge map={EMPLOYEE_STATUS} value={e.status} />
        </div>
      </div>
      <dl className="kv">
        <dt>Département</dt><dd>{depName}</dd>
        <dt>Équipe</dt><dd>{e.team_name ?? "—"}</dd>
        <dt>Date d'embauche</dt><dd>{fmtDate(e.hire_date)}</dd>
        <dt>Compte lié</dt><dd>{e.user_id ? `Utilisateur #${e.user_id}` : "Aucun"}</dd>
      </dl>
      <div className="divider" />
      <div className="field-label" style={{ marginBottom: 10 }}>Compétences</div>
      {e.skills.length ? (
        <div className="stack-sm">
          {e.skills.map((s) => (
            <div key={s.id} className="row-between">
              <span>{s.name} <span className="faint" style={{ fontSize: 12 }}>· {s.category}</span></span>
              <span className="row" style={{ gap: 4 }}>
                {[1, 2, 3, 4, 5].map((n) => (
                  <i key={n} style={{ width: 18, height: 6, borderRadius: 3, background: n <= (s.level ?? 0) ? "var(--teal-400)" : "rgba(255,255,255,0.1)" }} />
                ))}
              </span>
            </div>
          ))}
        </div>
      ) : <span className="muted">Aucune compétence renseignée.</span>}
    </Modal>
  );
}

export default function EmployeesPage() {
  const { can } = useAuth();
  const [params] = useSearchParams();
  const [tab, setTab] = useState<"employees" | "teams">("employees");
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState(params.get("search") ?? "");
  const [dep, setDep] = useState("");
  const [team, setTeam] = useState("");
  const [status, setStatus] = useState("");
  const [viewing, setViewing] = useState<Employee | null>(null);
  const [editing, setEditing] = useState<Employee | null | "new">(null);
  const q = useDebounce(search);

  const list = useAsync(() => employeeApi.list({ page, size: 12, search: q, department_id: dep, team_id: team, status }),
    [page, q, dep, team, status]);
  const departments = useAsync(() => adminApi.departments(), []);
  const teams = useAsync(() => employeeApi.teams(), []);
  const skills = useAsync(() => employeeApi.skills(), []);
  const allEmployees = useAsync(() => employeeApi.list({ size: 100 }), []);
  const depName = useMemo(() => {
    const m = new Map((departments.data ?? []).map((d) => [d.id, d.name]));
    return (id: number | null) => (id ? m.get(id) ?? `#${id}` : "—");
  }, [departments.data]);

  const reset = () => setPage(1);
  const canWrite = can("employees:write");

  return (
    <>
      <PageHeader eyebrow="Ressources humaines" title="Employés" accent="& équipes"
        description="Fiches collaborateurs, rattachements, équipes et compétences."
        actions={canWrite && tab === "employees" && (
          <Button variant="primary" icon={<Plus size={16} />} onClick={() => setEditing("new")}>Nouvel employé</Button>
        )} />
      <div style={{ marginBottom: 22 }}>
        <Tabs value={tab} onChange={setTab} items={[
          { value: "employees", label: "Employés", icon: <Briefcase size={15} /> },
          { value: "teams", label: "Équipes", icon: <Users size={15} /> },
        ]} />
      </div>

      {tab === "teams" ? (
        teams.loading ? <Loading /> : <TeamsTab teams={teams.data ?? []} departments={departments.data ?? []}
          employees={allEmployees.data?.items ?? []} reload={teams.reload} />
      ) : (
        <div className="card card-flush fade-up">
          <div className="toolbar">
            <div className="input-icon"><Search size={16} />
              <Input placeholder="Nom, e-mail ou poste…" value={search} onChange={(e) => { setSearch(e.target.value); reset(); }} />
            </div>
            <Select value={dep} onChange={(e) => { setDep(e.target.value); reset(); }} placeholder="Tous les départements"
              options={(departments.data ?? []).map((d) => ({ value: d.id, label: d.name }))} />
            <Select value={team} onChange={(e) => { setTeam(e.target.value); reset(); }} placeholder="Toutes les équipes"
              options={(teams.data ?? []).map((t) => ({ value: t.id, label: t.name }))} />
            <Select value={status} onChange={(e) => { setStatus(e.target.value); reset(); }} placeholder="Tous les statuts"
              options={options(EMPLOYEE_STATUS)} />
          </div>
          {list.error && <div style={{ padding: 18 }}><ErrorBox error={list.error} onRetry={list.reload} /></div>}
          {list.loading && !list.data ? <Loading rows={8} /> : !list.data?.items.length ? (
            <EmptyState icon={<Briefcase size={24} />} title="Aucun employé trouvé" text="Ajustez la recherche ou les filtres." />
          ) : (
            <>
              <div className="table-wrap"><table className="table">
                <thead><tr><th>Employé</th><th>Poste</th><th>Département</th><th>Équipe</th><th>Compétences</th><th>Statut</th></tr></thead>
                <tbody>
                  {list.data.items.map((e) => (
                    <tr key={e.id} className="clickable" onClick={() => setViewing(e)}>
                      <td><div className="row"><Avatar name={e.full_name} />
                        <div><div className="cell-main">{e.full_name}</div><div className="cell-sub">{e.email}</div></div></div></td>
                      <td>{e.job_title}</td>
                      <td className="muted">{depName(e.department_id)}</td>
                      <td>{e.team_name ? <Badge>{e.team_name}</Badge> : <span className="faint">—</span>}</td>
                      <td><div className="chip-list">{e.skills.slice(0, 2).map((s) => <Badge key={s.id} tone="teal">{s.name}</Badge>)}
                        {e.skills.length > 2 && <Badge>+{e.skills.length - 2}</Badge>}</div></td>
                      <td><LabelBadge map={EMPLOYEE_STATUS} value={e.status} /></td>
                    </tr>
                  ))}
                </tbody>
              </table></div>
              <Pagination page={list.data.page} pages={list.data.pages} total={list.data.total} onChange={setPage} />
            </>
          )}
        </div>
      )}

      {viewing && <EmployeeDetail e={viewing} depName={depName(viewing.department_id)} onClose={() => setViewing(null)}
        onEdit={canWrite ? () => { setEditing(viewing); setViewing(null); } : undefined} />}
      {editing && <EmployeeForm employee={editing === "new" ? null : editing} departments={departments.data ?? []}
        teams={teams.data ?? []} skills={skills.data ?? []} onClose={() => setEditing(null)}
        onSaved={() => { setEditing(null); list.reload(); teams.reload(); }} />}
    </>
  );
}
