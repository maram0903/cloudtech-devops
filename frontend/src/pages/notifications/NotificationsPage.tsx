import { useState } from "react";
import { useNavigate, useOutletContext } from "react-router-dom";
import { AlertTriangle, Bell, CheckCheck, ClipboardList, Info, Settings2, Siren } from "lucide-react";
import { notificationApi } from "@/api";
import { useAsync } from "@/hooks/useAsync";
import { Badge, Button, Card, EmptyState, ErrorBox, Loading, PageHeader, Pagination, Switch, Tabs, useToast } from "@/components/ui";
import type { Notification, Preferences } from "@/types";
import { fmtDateTime, timeAgo } from "@/utils/format";

const CATEGORY = {
  incident: { label: "Incident", icon: Siren, tone: "danger" },
  alert: { label: "Alerte", icon: AlertTriangle, tone: "warning" },
  task: { label: "Tâche", icon: ClipboardList, tone: "info" },
  system: { label: "Système", icon: Info, tone: "teal" },
} as const;

const PREFS: { key: keyof Preferences; label: string; desc: string }[] = [
  { key: "incident", label: "Incidents", desc: "Nouveaux incidents, assignations et changements d'état" },
  { key: "alert", label: "Alertes de supervision", desc: "Anomalies détectées sur les services surveillés" },
  { key: "task", label: "Tâches", desc: "Nouvelles tâches qui vous sont confiées" },
  { key: "system", label: "Annonces", desc: "Messages diffusés par l'administration" },
  { key: "email_digest", label: "Récapitulatif par e-mail", desc: "Synthèse quotidienne (préparé pour une phase ultérieure)" },
];

function PreferencesCard() {
  const toast = useToast();
  const prefs = useAsync(() => notificationApi.preferences(), []);
  if (prefs.loading || !prefs.data) return <Card><Loading /></Card>;
  const update = async (key: keyof Preferences, v: boolean) => {
    const next = { ...prefs.data!, [key]: v };
    prefs.setData(next);
    try { await notificationApi.savePreferences(next); toast.success("Préférences enregistrées"); }
    catch (e) { toast.error(e); prefs.reload(); }
  };
  return (
    <Card title="Préférences" icon={<Settings2 size={18} />} subtitle="Choisissez les notifications que vous recevez.">
      {PREFS.map((p) => (
        <div key={p.key} className="list-item">
          <div className="grow"><div style={{ fontWeight: 600, fontSize: 13 }}>{p.label}</div><div className="cell-sub">{p.desc}</div></div>
          <Switch checked={prefs.data![p.key]} onChange={(v) => update(p.key, v)} />
        </div>
      ))}
    </Card>
  );
}

export default function NotificationsPage() {
  const navigate = useNavigate();
  const toast = useToast();
  const { refreshUnread } = useOutletContext<{ refreshUnread: () => void }>();
  const [filter, setFilter] = useState<"all" | "unread">("all");
  const [page, setPage] = useState(1);
  const list = useAsync(() => notificationApi.list({ page, size: 15, unread_only: filter === "unread" }), [page, filter], { pollMs: 20000 });

  const open = async (n: Notification) => {
    if (!n.is_read) { await notificationApi.markRead(n.id).catch(() => undefined); refreshUnread(); list.reload(); }
    if (n.link) navigate(n.link);
  };

  return (
    <>
      <PageHeader eyebrow="Centre de notifications" title="Notifications"
        description="Alertes, incidents, tâches et annonces qui vous concernent."
        actions={<Button icon={<CheckCheck size={16} />} onClick={async () => {
          const r = await notificationApi.markAllRead(); toast.success(`${r.updated} notification(s) marquée(s) comme lue(s)`);
          refreshUnread(); list.reload();
        }}>Tout marquer comme lu</Button>} />

      <div className="detail-grid">
        <div className="card card-flush">
          <div className="toolbar">
            <Tabs value={filter} onChange={(v) => { setFilter(v); setPage(1); }}
              items={[{ value: "all", label: "Toutes" }, { value: "unread", label: "Non lues" }]} />
          </div>
          <ErrorBox error={list.error} onRetry={list.reload} />
          {list.loading && !list.data ? <Loading rows={6} /> : !list.data?.items.length ? (
            <EmptyState icon={<Bell size={24} />} title="Vous êtes à jour" text="Aucune notification à afficher." />
          ) : (
            <>
              {list.data.items.map((n) => {
                const c = CATEGORY[n.category];
                const I = c.icon;
                return (
                  <div key={n.id} className={`notif-item ${n.is_read ? "" : "unread"}`} onClick={() => open(n)} style={{ padding: "16px 20px" }}>
                    <span className="stat-icon" style={{ width: 38, height: 38, background: `var(--${c.tone === "teal" ? "teal" : c.tone}-soft)`,
                      color: `var(--${c.tone === "teal" ? "teal-400" : c.tone})`, borderRadius: 11, display: "grid", placeItems: "center", flexShrink: 0 }}>
                      <I size={18} /></span>
                    <div className="grow">
                      <div className="row-between"><span className="n-title" style={{ fontWeight: n.is_read ? 500 : 700 }}>{n.title}</span>
                        <span className="n-time" title={fmtDateTime(n.created_at)}>{timeAgo(n.created_at)}</span></div>
                      <div className="n-msg" style={{ fontSize: 12.5 }}>{n.message}</div>
                      <div className="row" style={{ marginTop: 8, gap: 6 }}>
                        <Badge tone={c.tone}>{c.label}</Badge>
                        {!n.is_read && <Badge tone="teal" dot live>Nouveau</Badge>}
                      </div>
                    </div>
                  </div>
                );
              })}
              <Pagination page={list.data.page} pages={list.data.pages} total={list.data.total} onChange={setPage} />
            </>
          )}
        </div>
        <PreferencesCard />
      </div>
    </>
  );
}
