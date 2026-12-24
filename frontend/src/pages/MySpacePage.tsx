import { useState } from "react";
import { Link } from "react-router-dom";
import { Briefcase, CalendarClock, ClipboardList, FolderKanban, Mail, Phone, ShieldCheck, Users } from "lucide-react";
import { employeeApi, projectApi } from "@/api";
import { useAuth } from "@/auth/AuthContext";
import { useAsync } from "@/hooks/useAsync";
import { Avatar, Badge, Card, EmptyState, LabelBadge, Loading, PageHeader, Progress, Select, useToast } from "@/components/ui";
import type { TaskStatus } from "@/types";
import { PRIORITY, PROJECT_STATUS, ROLE, TASK_STATUS, options } from "@/utils/labels";
import { fmtDate } from "@/utils/format";

export default function MySpacePage() {
  const { user, can } = useAuth();
  const toast = useToast();
  const [showDone, setShowDone] = useState(false);
  const profile = useAsync(() => employeeApi.me().catch(() => null), []);
  const tasks = useAsync(() => projectApi.myTasks(showDone), [showDone]);
  const projects = useAsync(() => projectApi.list({ mine: true, size: 6 }), []);

  const setStatus = async (id: number, status: TaskStatus) => {
    try { await projectApi.updateTask(id, { status }); toast.success("État de la tâche mis à jour"); tasks.reload(); projects.reload(); }
    catch (e) { toast.error(e); }
  };
  const p = profile.data;

  return (
    <>
      <PageHeader eyebrow="Espace personnel" title="Mon" accent="espace" description="Votre profil, vos affectations et vos tâches." />
      <div className="detail-grid">
        <div className="stack">
          <Card title="Mes tâches" icon={<ClipboardList size={18} />} flush
            actions={<label className="checkbox"><input type="checkbox" checked={showDone} onChange={(e) => setShowDone(e.target.checked)} /> Inclure terminées</label>}>
            {tasks.loading && !tasks.data ? <Loading rows={4} /> : !tasks.data?.length ? (
              <EmptyState icon={<ClipboardList size={24} />} title="Aucune tâche" text="Aucune tâche ne vous est actuellement assignée." />
            ) : (
              <div className="table-wrap"><table className="table">
                <thead><tr><th>Tâche</th><th>Priorité</th><th>Échéance</th><th style={{ width: 170 }}>État</th></tr></thead>
                <tbody>
                  {tasks.data.map((t) => {
                    const overdue = t.due_date && t.status !== "done" && new Date(t.due_date) < new Date(new Date().toDateString());
                    return (
                      <tr key={t.id}>
                        <td><div className="cell-main">{t.title}</div>
                          <div className="cell-sub"><Link to={`/projets/${t.project_id}`}>{t.project_code} · {t.project_name}</Link></div></td>
                        <td><LabelBadge map={PRIORITY} value={t.priority} dot={false} /></td>
                        <td className="nowrap" style={{ color: overdue ? "var(--danger)" : undefined }}>
                          <CalendarClock size={13} style={{ verticalAlign: -2 }} /> {fmtDate(t.due_date)}</td>
                        <td>{can("tasks:update") ? (
                          <Select value={t.status} options={options(TASK_STATUS)} onChange={(e) => setStatus(t.id, e.target.value as TaskStatus)}
                            style={{ height: 34, fontSize: 12.5 }} />
                        ) : <LabelBadge map={TASK_STATUS} value={t.status} />}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table></div>
            )}
          </Card>

          <Card title="Mes projets" icon={<FolderKanban size={18} />}>
            {projects.loading ? <Loading rows={2} /> : !projects.data?.items.length ? (
              <EmptyState title="Aucune affectation" text="Vous n'êtes affecté(e) à aucun projet pour le moment." />
            ) : (
              <div className="grid grid-2" style={{ gap: 14 }}>
                {projects.data.items.map((pr) => (
                  <Link key={pr.id} to={`/projets/${pr.id}`} className="card card-interactive" style={{ padding: 16, textDecoration: "none", color: "inherit" }}>
                    <div className="row-between"><span className="mono accent">{pr.code}</span><LabelBadge map={PROJECT_STATUS} value={pr.status} /></div>
                    <b style={{ display: "block", margin: "10px 0 12px", fontSize: 14 }}>{pr.name}</b>
                    <Progress value={pr.progress} />
                    <div className="cell-sub" style={{ marginTop: 8 }}>{pr.progress} % · échéance {fmtDate(pr.due_date)}</div>
                  </Link>
                ))}
              </div>
            )}
          </Card>
        </div>

        <div className="stack">
          <Card>
            <div style={{ textAlign: "center" }}>
              <div style={{ display: "grid", placeItems: "center" }}><Avatar size="lg" name={user?.full_name} /></div>
              <h3 style={{ marginTop: 14, fontSize: 18 }}>{user?.full_name}</h3>
              <p className="muted" style={{ fontSize: 13 }}>{p?.job_title ?? user?.email}</p>
              <div style={{ marginTop: 10 }}><LabelBadge map={ROLE} value={user?.role} dot={false} /></div>
            </div>
            <div className="divider" />
            {profile.loading ? <Loading rows={3} /> : (
              <div className="stack-sm" style={{ fontSize: 13, color: "var(--text-2)" }}>
                <span className="row" style={{ gap: 10 }}><Mail size={15} className="accent" />{user?.email}</span>
                {p && <>
                  <span className="row" style={{ gap: 10 }}><Phone size={15} className="accent" />{p.phone ?? "—"}</span>
                  <span className="row" style={{ gap: 10 }}><Users size={15} className="accent" />{p.team_name ?? "Sans équipe"}</span>
                  <span className="row" style={{ gap: 10 }}><Briefcase size={15} className="accent" />Depuis le {fmtDate(p.hire_date)}</span>
                </>}
                {!p && <span className="faint">Aucune fiche employé n'est liée à ce compte.</span>}
              </div>
            )}
          </Card>
          {p?.skills.length ? (
            <Card title="Mes compétences">
              <div className="stack-sm">{p.skills.map((s) => (
                <div key={s.id}>
                  <div className="row-between" style={{ fontSize: 12.5, marginBottom: 6 }}><span>{s.name}</span><span className="muted">{s.level}/5</span></div>
                  <Progress value={(s.level ?? 0) * 20} />
                </div>
              ))}</div>
            </Card>
          ) : null}
          <Card title="Mes droits" icon={<ShieldCheck size={18} />}>
            <div className="chip-list">{user?.permissions.map((perm) => <Badge key={perm} tone="teal">{perm}</Badge>)}</div>
          </Card>
        </div>
      </div>
    </>
  );
}
