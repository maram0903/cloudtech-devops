import { useState, type ReactNode } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Bot, CheckCircle2, Clock3, Hand, MessageSquare, PlayCircle, RotateCcw, Send, Server, Settings2,
  Lock, UserCheck } from "lucide-react";
import { authApi, incidentApi } from "@/api";
import { useAuth } from "@/auth/AuthContext";
import { useAsync } from "@/hooks/useAsync";
import { Avatar, Button, Card, ErrorBox, Field, LabelBadge, Loading, Modal, PageHeader, Select, Textarea,
  useToast } from "@/components/ui";
import type { IncidentStatus } from "@/types";
import { INCIDENT_STATUS, PRIORITY, SLA_STATE } from "@/utils/labels";
import { fmtDateTime, fmtMinutes, timeAgo } from "@/utils/format";

const NEXT: Record<IncidentStatus, { to: IncidentStatus; label: string; icon: ReactNode; variant: "primary" | "secondary" }[]> = {
  open: [{ to: "in_progress", label: "Démarrer le traitement", icon: <PlayCircle size={16} />, variant: "secondary" },
         { to: "resolved", label: "Résoudre", icon: <CheckCircle2 size={16} />, variant: "primary" }],
  in_progress: [{ to: "open", label: "Remettre en file", icon: <RotateCcw size={16} />, variant: "secondary" },
                { to: "resolved", label: "Résoudre", icon: <CheckCircle2 size={16} />, variant: "primary" }],
  resolved: [{ to: "in_progress", label: "Rouvrir", icon: <RotateCcw size={16} />, variant: "secondary" },
             { to: "closed", label: "Clôturer", icon: <Lock size={16} />, variant: "primary" }],
  closed: [],
};

export default function IncidentDetailPage() {
  const { id } = useParams();
  const iid = Number(id);
  const { can, user } = useAuth();
  const toast = useToast();
  const inc = useAsync(() => incidentApi.get(iid), [iid], { pollMs: 30000 });
  const techs = useAsync(() => (can("incidents:assign") ? authApi.directory("technician,admin") : Promise.resolve([])), []);
  const [comment, setComment] = useState("");
  const [sending, setSending] = useState(false);
  const [resolving, setResolving] = useState(false);
  const [note, setNote] = useState("");
  const [assignee, setAssignee] = useState("");
  const [busy, setBusy] = useState(false);

  if (inc.loading && !inc.data) return <Loading />;
  if (inc.error) return <ErrorBox error={inc.error} onRetry={inc.reload} />;
  const i = inc.data!;
  const write = can("incidents:write");
  const editable = i.status !== "closed";

  const changeStatus = async (to: IncidentStatus, n?: string) => {
    setBusy(true);
    try { const d = await incidentApi.setStatus(i.id, to, n); inc.setData(d); toast.success(`Incident ${INCIDENT_STATUS[to].label.toLowerCase()}`); }
    catch (e) { toast.error(e); }
    setBusy(false);
  };
  const assign = async (userId?: number) => {
    setBusy(true);
    try { const d = await incidentApi.assign(i.id, userId); inc.setData(d); toast.success("Assignation mise à jour"); setAssignee(""); }
    catch (e) { toast.error(e); }
    setBusy(false);
  };

  return (
    <>
      <Link to="/incidents" className="btn btn-ghost btn-sm" style={{ marginBottom: 12 }}><ArrowLeft size={15} /> Tous les incidents</Link>
      <PageHeader eyebrow={i.reference} title={i.title}
        actions={<div className="row wrap">
          <LabelBadge map={PRIORITY} value={i.severity} />
          <LabelBadge map={INCIDENT_STATUS} value={i.status} dot={false} />
        </div>} />

      <div className="detail-grid">
        <div className="stack">
          <Card title="Description" icon={<MessageSquare size={18} />}>
            <p style={{ whiteSpace: "pre-wrap", color: "var(--text-2)" }}>{i.description || "Aucune description."}</p>
            {i.resolution_note && (
              <div className="alert-box info" style={{ marginTop: 16 }}><CheckCircle2 size={18} />
                <div><b>Note de résolution</b><div>{i.resolution_note}</div></div></div>
            )}
          </Card>

          {write && editable && NEXT[i.status].length > 0 && (
            <Card title="Cycle de vie" icon={<Settings2 size={18} />} subtitle="Seules les transitions autorisées sont proposées.">
              <div className="row wrap">
                {NEXT[i.status].map((n) => (
                  <Button key={n.to} variant={n.variant} icon={n.icon} disabled={busy}
                    onClick={() => (n.to === "resolved" ? setResolving(true) : changeStatus(n.to))}>{n.label}</Button>
                ))}
              </div>
            </Card>
          )}

          <Card title="Activité" icon={<Clock3 size={18} />} subtitle={`${i.comments.length} évènement(s)`}>
            <div className="timeline">
              {i.comments.map((c) => c.kind === "system" ? (
                <div key={c.id} className="timeline-item system">
                  <span className="sys-dot"><Bot size={14} /></span>
                  <div className="bubble">{c.body} · <span className="faint">{timeAgo(c.created_at)}</span></div>
                </div>
              ) : (
                <div key={c.id} className="timeline-item">
                  <Avatar size="sm" name={c.author_name} />
                  <div className="bubble">
                    <div className="who"><span>{c.author_name}{c.author_user_id === user?.id && <span className="accent"> (vous)</span>}</span>
                      <time>{fmtDateTime(c.created_at)}</time></div>
                    <div style={{ whiteSpace: "pre-wrap", fontSize: 13.5 }}>{c.body}</div>
                  </div>
                </div>
              ))}
            </div>
            {write && editable && (
              <div className="row" style={{ marginTop: 18, alignItems: "flex-end" }}>
                <Textarea rows={2} placeholder="Ajouter un commentaire, un diagnostic, une action menée…" value={comment}
                  onChange={(e) => setComment(e.target.value)} style={{ minHeight: 64 }} />
                <Button variant="primary" iconOnly icon={<Send size={16} />} loading={sending} disabled={!comment.trim()}
                  aria-label="Envoyer" onClick={async () => {
                    setSending(true);
                    try { await incidentApi.comment(i.id, comment.trim()); setComment(""); inc.reload(); }
                    catch (e) { toast.error(e); }
                    setSending(false);
                  }} />
              </div>
            )}
          </Card>
        </div>

        <div className="stack">
          <Card title="SLA">
            <LabelBadge map={SLA_STATE} value={i.sla.state} dot={false} />
            {i.sla.remaining_minutes !== null && (
              <div className="stat-value" style={{ marginTop: 14, color: i.sla.remaining_minutes < 0 ? "var(--danger)" : undefined }}>
                {i.sla.remaining_minutes < 0 ? "−" : ""}{fmtMinutes(i.sla.remaining_minutes)}
              </div>
            )}
            <div className="stat-label">{i.sla.remaining_minutes === null ? "Délai de résolution clôturé" :
              i.sla.remaining_minutes < 0 ? "de dépassement" : "restant avant échéance"}</div>
            <div className="divider" />
            <dl className="kv" style={{ gridTemplateColumns: "120px 1fr" }}>
              <dt>Prise en charge</dt><dd>{fmtDateTime(i.response_due_at)}{i.sla.response_breached && <span style={{ color: "var(--danger)" }}> · dépassée</span>}</dd>
              <dt>Résolution</dt><dd>{fmtDateTime(i.resolution_due_at)}</dd>
            </dl>
          </Card>

          <Card title="Responsable" icon={<UserCheck size={18} />}>
            {i.assignee_name ? (
              <div className="row"><Avatar name={i.assignee_name} /><div><b>{i.assignee_name}</b>
                <div className="cell-sub">Pris en charge {timeAgo(i.acknowledged_at)}</div></div></div>
            ) : <p className="muted">Aucun technicien assigné.</p>}
            {can("incidents:assign") && editable && i.status !== "resolved" && (
              <div className="stack-sm" style={{ marginTop: 16 }}>
                {i.assignee_user_id !== user?.id && (
                  <Button variant="primary" icon={<Hand size={16} />} loading={busy} onClick={() => assign()}>Prendre en charge</Button>
                )}
                <div className="row">
                  <Select value={assignee} onChange={(e) => setAssignee(e.target.value)} placeholder="Assigner à…"
                    options={(techs.data ?? []).filter((t) => t.id !== i.assignee_user_id).map((t) => ({ value: t.id, label: t.full_name }))} />
                  <Button disabled={!assignee || busy} onClick={() => assign(Number(assignee))}>OK</Button>
                </div>
              </div>
            )}
          </Card>

          <Card title="Informations" icon={<Server size={18} />}>
            <dl className="kv" style={{ gridTemplateColumns: "110px 1fr" }}>
              <dt>Service</dt><dd>{i.service_name ?? "—"}</dd>
              <dt>Source</dt><dd>{i.source === "monitoring" ? `Supervision (alerte #${i.alert_id})` : "Déclaration manuelle"}</dd>
              <dt>Déclarant</dt><dd>{i.reporter_name}</dd>
              <dt>Ouvert le</dt><dd>{fmtDateTime(i.created_at)}</dd>
              <dt>Résolu le</dt><dd>{fmtDateTime(i.resolved_at)}</dd>
              <dt>Clôturé le</dt><dd>{fmtDateTime(i.closed_at)}</dd>
            </dl>
          </Card>
        </div>
      </div>

      <Modal open={resolving} onClose={() => setResolving(false)} title="Résoudre l'incident"
        footer={<><Button variant="ghost" onClick={() => setResolving(false)}>Annuler</Button>
          <Button variant="primary" disabled={note.trim().length < 5} loading={busy}
            onClick={async () => { await changeStatus("resolved", note.trim()); setResolving(false); setNote(""); }}>Confirmer la résolution</Button></>}>
        <Field label="Note de résolution" required hint="Cause identifiée et action corrective (5 caractères minimum).">
          <Textarea rows={4} value={note} onChange={(e) => setNote(e.target.value)} />
        </Field>
      </Modal>
    </>
  );
}
