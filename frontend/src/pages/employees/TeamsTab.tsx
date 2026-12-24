import { useState } from "react";
import { Pencil, Plus, Users } from "lucide-react";
import { employeeApi } from "@/api";
import { useAuth } from "@/auth/AuthContext";
import { Avatar, Badge, Button, Card, EmptyState, Field, Input, Modal, Select, Textarea, useToast } from "@/components/ui";
import type { Department, Employee, Team } from "@/types";

function TeamForm({ team, departments, employees, onClose, onSaved }: {
  team: Team | null; departments: Department[]; employees: Employee[]; onClose: () => void; onSaved: () => void;
}) {
  const toast = useToast();
  const [name, setName] = useState(team?.name ?? "");
  const [description, setDescription] = useState(team?.description ?? "");
  const [dep, setDep] = useState(team?.department_id ? String(team.department_id) : "");
  const [lead, setLead] = useState(team?.lead_employee_id ? String(team.lead_employee_id) : "");
  const [saving, setSaving] = useState(false);
  const valid = name.trim().length >= 2;
  const save = async () => {
    setSaving(true);
    const body = { name, description, department_id: dep ? Number(dep) : null, lead_employee_id: lead ? Number(lead) : null };
    try {
      if (team) await employeeApi.updateTeam(team.id, body); else await employeeApi.createTeam(body);
      toast.success(team ? "Équipe mise à jour" : "Équipe créée");
      onSaved();
    } catch (e) { toast.error(e); }
    setSaving(false);
  };
  return (
    <Modal open onClose={onClose} title={team ? "Modifier l'équipe" : "Nouvelle équipe"}
      footer={<><Button variant="ghost" onClick={onClose}>Annuler</Button>
        <Button variant="primary" disabled={!valid} loading={saving} onClick={save}>Enregistrer</Button></>}>
      <div className="form-grid">
        <Field label="Nom" required error={name && !valid ? "2 caractères minimum" : undefined}>
          <Input value={name} onChange={(e) => setName(e.target.value)} />
        </Field>
        <Field label="Département">
          <Select value={dep} onChange={(e) => setDep(e.target.value)} placeholder="— Aucun —"
            options={departments.map((d) => ({ value: d.id, label: d.name }))} />
        </Field>
        <Field label="Responsable" className="full">
          <Select value={lead} onChange={(e) => setLead(e.target.value)} placeholder="— Aucun —"
            options={employees.map((e) => ({ value: e.id, label: `${e.full_name} · ${e.job_title}` }))} />
        </Field>
        <Field label="Description" className="full"><Textarea rows={3} value={description} onChange={(e) => setDescription(e.target.value)} /></Field>
      </div>
    </Modal>
  );
}

export default function TeamsTab({ teams, departments, employees, reload }: {
  teams: Team[]; departments: Department[]; employees: Employee[]; reload: () => void;
}) {
  const { can } = useAuth();
  const [editing, setEditing] = useState<Team | null | "new">(null);
  const depName = (id: number | null) => departments.find((d) => d.id === id)?.name ?? "—";

  return (
    <div className="stack">
      {can("employees:write") && <div className="row" style={{ justifyContent: "flex-end" }}>
        <Button variant="primary" icon={<Plus size={16} />} onClick={() => setEditing("new")}>Nouvelle équipe</Button>
      </div>}
      {!teams.length ? <Card><EmptyState icon={<Users size={24} />} title="Aucune équipe" /></Card> : (
        <div className="grid grid-3">
          {teams.map((t) => (
            <Card key={t.id}>
              <div className="row-between">
                <Badge tone="teal" dot>{t.member_count} membre(s)</Badge>
                {can("employees:write") && <Button size="sm" variant="ghost" iconOnly icon={<Pencil size={15} />}
                  onClick={() => setEditing(t)} aria-label="Modifier" />}
              </div>
              <h3 style={{ fontSize: 16, margin: "14px 0 4px" }}>{t.name}</h3>
              <p className="muted" style={{ fontSize: 12.5, minHeight: 38 }}>{t.description || "—"}</p>
              <div className="divider" style={{ margin: "14px 0" }} />
              <div className="row-between" style={{ fontSize: 12.5 }}>
                <span className="row" style={{ gap: 8 }}><Avatar size="sm" name={t.lead_name} />{t.lead_name ?? "Sans responsable"}</span>
                <span className="muted">{depName(t.department_id)}</span>
              </div>
            </Card>
          ))}
        </div>
      )}
      {editing && <TeamForm team={editing === "new" ? null : editing} departments={departments} employees={employees}
        onClose={() => setEditing(null)} onSaved={() => { setEditing(null); reload(); }} />}
    </div>
  );
}
