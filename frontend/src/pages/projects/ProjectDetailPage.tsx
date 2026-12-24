import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, CalendarClock, Flag, Pencil, Plus, UserMinus, UserPlus, Users } from "lucide-react";
import { adminApi, employeeApi, projectApi } from "@/api";
import { useAuth } from "@/auth/AuthContext";
import { useAsync } from "@/hooks/useAsync";
import { Avatar, Badge, Button, Card, EmptyState, ErrorBox, Field, Input, LabelBadge, Loading, Modal, PageHeader,
  Progress, Select, useToast } from "@/components/ui";
import type { Task, TaskStatus } from "@/types";
import { PRIORITY, PROJECT_STATUS, TASK_STATUS } from "@/utils/labels";
import { fmtDate } from "@/utils/format";
import { ProjectForm } from "./ProjectForm";
import { TaskForm } from "./TaskForm";

const COLUMNS: TaskStatus[] = ["todo", "in_progress", "review", "done"];

function AddMember({ projectId, existing, onClose, onSaved }: { projectId: number; existing: number[]; onClose: () => void; onSaved: () => void }) {
  const toast = useToast();
  const employees = useAsync(() => employeeApi.list({ size: 100, status: "active" }), []);
  const [emp, setEmp] = useState("");
  const [role, setRole] = useState("Contributeur");
  const [allocation, setAllocation] = useState(100);
  const [saving, setSaving] = useState(false);
  return (
    <Modal open onClose={onClose} title="Affecter un membre"
      footer={<><Button variant="ghost" onClick={onClose}>Annuler</Button>
        <Button variant="primary" disabled={!emp || role.trim().length < 2} loading={saving} onClick={async () => {
          setSaving(true);
          try { await projectApi.addMember(projectId, { employee_id: Number(emp), role, allocation }); toast.success("Membre affecté"); onSaved(); }
          catch (e) { toast.error(e); }
          setSaving(false);
        }}>Affecter</Button></>}>
      <div className="form-grid">
        <Field label="Employé" required className="full">
          <Select value={emp} onChange={(e) => setEmp(e.target.value)} placeholder={employees.loading ? "Chargement…" : "Choisir un employé"}
            options={(employees.data?.items ?? []).filter((e) => !existing.includes(e.id))
              .map((e) => ({ value: e.id, label: `${e.full_name} · ${e.job_title}` }))} />
        </Field>
        <Field label="Rôle dans le projet" required><Input value={role} onChange={(e) => setRole(e.target.value)} /></Field>
        <Field label="Allocation (%)">
          <Input type="number" min={5} max={100} step={5} value={allocation} onChange={(e) => setAllocation(Number(e.target.value))} />
        </Field>
      </div>
    </Modal>
  );
}

export default function ProjectDetailPage() {
  const { id } = useParams();
  const pid = Number(id);
  const { can, user } = useAuth();
  const toast = useToast();
  const project = useAsync(() => projectApi.get(pid), [pid]);
  const departments = useAsync(() => adminApi.departments(), []);
  const [taskModal, setTaskModal] = useState<Task | null | "new">(null);
  const [editing, setEditing] = useState(false);
  const [addingMember, setAddingMember] = useState(false);
  const manage = can("projects:write");

  if (project.loading && !project.data) return <Loading />;
  if (project.error) return <ErrorBox error={project.error} onRetry={project.reload} />;
  const p = project.data!;
  const dep = departments.data?.find((d) => d.id === p.department_id);

  return (
    <>
      <Link to="/projets" className="btn btn-ghost btn-sm" style={{ marginBottom: 12 }}><ArrowLeft size={15} /> Tous les projets</Link>
      <PageHeader eyebrow={`Projet ${p.code}`} title={p.name} description={p.description}
        actions={manage && <>
          <Button icon={<Pencil size={15} />} onClick={() => setEditing(true)}>Modifier</Button>
          <Button variant="primary" icon={<Plus size={16} />} onClick={() => setTaskModal("new")}>Nouvelle tâche</Button>
        </>} />

      <div className="grid grid-4" style={{ marginBottom: 20 }}>
        <Card>
          <div className="field-label">Statut & priorité</div>
          <div className="row" style={{ marginTop: 12 }}><LabelBadge map={PROJECT_STATUS} value={p.status} /><LabelBadge map={PRIORITY} value={p.priority} dot={false} /></div>
        </Card>
        <Card>
          <div className="row-between"><span className="field-label">Avancement</span><b>{p.progress} %</b></div>
          <div style={{ marginTop: 16 }}><Progress value={p.progress} /></div>
          <div className="cell-sub" style={{ marginTop: 8 }}>{p.done_count} / {p.task_count} tâches terminées</div>
        </Card>
        <Card>
          <div className="field-label">Calendrier</div>
          <div className="stack-sm" style={{ marginTop: 10, fontSize: 13 }}>
            <span className="row" style={{ gap: 8 }}><Flag size={14} className="accent" />Début : {fmtDate(p.start_date)}</span>
            <span className="row" style={{ gap: 8, color: p.overdue ? "var(--danger)" : undefined }}>
              <CalendarClock size={14} className={p.overdue ? "" : "accent"} />Échéance : {fmtDate(p.due_date)}</span>
          </div>
        </Card>
        <Card>
          <div className="field-label">Responsable</div>
          <div className="row" style={{ marginTop: 12 }}><Avatar name={p.owner_name} />
            <div><b style={{ fontSize: 13 }}>{p.owner_name ?? "—"}</b><div className="cell-sub">{dep?.name ?? "Sans département"}</div></div></div>
        </Card>
      </div>

      <div className="detail-grid">
        <div className="kanban">
          {COLUMNS.map((col) => {
            const tasks = p.tasks.filter((t) => t.status === col);
            return (
              <div key={col} className="kanban-col">
                <h4><span>{TASK_STATUS[col].label}</span><span>{tasks.length}</span></h4>
                {tasks.map((t) => {
                  const overdue = t.due_date && t.status !== "done" && new Date(t.due_date) < new Date(new Date().toDateString());
                  const editable = manage || (can("tasks:update") && t.assignee_user_id === user?.id);
                  return (
                    <div key={t.id} className="task-card" onClick={() => editable ? setTaskModal(t) : toast.info("Seul l'assigné ou un gestionnaire peut modifier cette tâche")}>
                      <div className="t-title">{t.title}</div>
                      <div className="row-between">
                        <LabelBadge map={PRIORITY} value={t.priority} dot={false} />
                        {t.assignee_name ? <Avatar size="sm" name={t.assignee_name} /> : <span className="faint" style={{ fontSize: 11 }}>Non assignée</span>}
                      </div>
                      {t.due_date && <div className="cell-sub" style={{ marginTop: 8, color: overdue ? "var(--danger)" : undefined }}>
                        <CalendarClock size={12} style={{ verticalAlign: -2 }} /> {fmtDate(t.due_date)}</div>}
                    </div>
                  );
                })}
                {!tasks.length && <div className="faint" style={{ fontSize: 12, textAlign: "center", padding: 16 }}>Aucune tâche</div>}
              </div>
            );
          })}
        </div>

        <Card title="Équipe projet" icon={<Users size={18} />}
          actions={manage && <Button size="sm" variant="ghost" icon={<UserPlus size={15} />} onClick={() => setAddingMember(true)}>Affecter</Button>}>
          {!p.members.length ? <EmptyState title="Aucun membre" /> : p.members.map((m) => (
            <div key={m.employee_id} className="list-item">
              <Avatar name={m.member_name} />
              <div className="grow"><div style={{ fontWeight: 600, fontSize: 13 }}>{m.member_name}</div>
                <div className="cell-sub">{m.role} · {m.allocation} %</div></div>
              {manage && <Button size="sm" variant="ghost" iconOnly icon={<UserMinus size={15} />} aria-label="Retirer"
                onClick={async () => {
                  try { await projectApi.removeMember(p.id, m.employee_id); toast.success("Membre retiré"); project.reload(); }
                  catch (e) { toast.error(e); }
                }} />}
            </div>
          ))}
          {p.members.some((m) => m.user_id === user?.id) && <div style={{ marginTop: 12 }}><Badge tone="teal" dot>Vous faites partie de ce projet</Badge></div>}
        </Card>
      </div>

      {taskModal && <TaskForm projectId={p.id} task={taskModal === "new" ? null : taskModal} members={p.members}
        canManage={manage} onClose={() => setTaskModal(null)} onSaved={() => { setTaskModal(null); project.reload(); }} />}
      {editing && <ProjectForm project={p} departments={departments.data ?? []} onClose={() => setEditing(false)}
        onSaved={() => { setEditing(false); project.reload(); }} />}
      {addingMember && <AddMember projectId={p.id} existing={p.members.map((m) => m.employee_id)}
        onClose={() => setAddingMember(false)} onSaved={() => { setAddingMember(false); project.reload(); }} />}
    </>
  );
}
