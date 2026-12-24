import { Link, useNavigate } from "react-router-dom";
import { Activity, AlertTriangle, ArrowUpRight, CheckCircle2, Clock3, FolderKanban, RefreshCw, ServerCrash,
  ShieldCheck, Siren, Timer } from "lucide-react";
import { incidentApi, monitoringApi, projectApi, reportingApi } from "@/api";
import { useAuth } from "@/auth/AuthContext";
import { useAsync } from "@/hooks/useAsync";
import { AvailabilityBars, IncidentTrend, StatusDonut } from "@/components/charts";
import { Badge, Button, Card, EmptyState, ErrorBox, LabelBadge, Loading, PageHeader, StatCard } from "@/components/ui";
import { ALERT_SEVERITY, INCIDENT_STATUS, PRIORITY, PROJECT_STATUS, SERVICE_NAMES, SERVICE_STATUS,
  SLA_STATE, TASK_STATUS } from "@/utils/labels";
import { fmtDate, fmtMinutes, fmtNumber, timeAgo } from "@/utils/format";

function greeting() {
  const h = new Date().getHours();
  return h < 12 ? "Bonjour" : h < 18 ? "Bon après-midi" : "Bonsoir";
}

export default function DashboardPage() {
  const { user, can } = useAuth();
  const navigate = useNavigate();
  const overview = useAsync(() => reportingApi.overview(), [], { pollMs: 30000 });
  const myTasks = useAsync(() => projectApi.myTasks(), []);
  const alerts = useAsync(
    () => (can("monitoring:read") ? monitoringApi.alerts({ active_only: true, size: 5 }) : Promise.resolve(null)), []);
  const incidents = useAsync(
    () => (can("incidents:read") ? incidentApi.list({ status: "open,in_progress", size: 5 }) : Promise.resolve(null)), []);

  const k = overview.data?.kpis ?? {};
  const unavailable = Object.entries(overview.data?.sources ?? {}).filter(([, v]) => v === "unavailable").map(([s]) => s);

  return (
    <>
      <PageHeader
        eyebrow="Tableau de bord global"
        title={`${greeting()},`}
        accent={user?.full_name.split(" ")[0]}
        description="Vue d'ensemble de l'activité, de la santé des services et des incidents en cours."
        actions={<Button icon={<RefreshCw size={16} />} onClick={async () => {
          await reportingApi.overview(true).then((d) => overview.setData(d));
        }}>Actualiser</Button>}
      />

      {overview.error && <ErrorBox error={overview.error} onRetry={overview.reload} />}
      {unavailable.length > 0 && (
        <div className="alert-box warning" style={{ marginBottom: 20 }}>
          <AlertTriangle size={18} />
          <span>Indicateurs partiels : {unavailable.map((s) => SERVICE_NAMES[s] ?? s).join(", ")} temporairement indisponible(s).</span>
        </div>
      )}

      {overview.loading && !overview.data ? <Loading /> : (
        <div className="grid grid-4" style={{ marginBottom: 20 }}>
          <StatCard icon={<Activity size={20} />} label="Disponibilité des services (24 h)"
            value={fmtNumber(k.availability_24h, 2)} unit="%" delay={0}
            foot={<><ServerCrash size={14} /> {k.services_down ?? 0} indisponible(s) · {k.services_degraded ?? 0} dégradé(s)</>} />
          <StatCard icon={<Siren size={20} />} label="Incidents ouverts" value={fmtNumber(k.incidents_open)} tone="danger" delay={60}
            foot={k.mttr_minutes !== undefined ? <><Timer size={14} /> MTTR {fmtMinutes(k.mttr_minutes)}</> : <><AlertTriangle size={14} /> {k.alerts_open ?? 0} alerte(s) active(s)</>} />
          <StatCard icon={<FolderKanban size={20} />} label="Projets actifs" value={fmtNumber(k.projects_active)} tone="info" delay={120}
            foot={<><Clock3 size={14} /> {k.tasks_overdue ?? 0} tâche(s) en retard</>} />
          {k.sla_compliance !== undefined ? (
            <StatCard icon={<ShieldCheck size={20} />} label="Respect des SLA (30 j)" value={fmtNumber(k.sla_compliance, 1)} unit="%"
              tone="success" delay={180} foot={<><CheckCircle2 size={14} /> {k.tasks_done_last_7d ?? 0} tâches terminées en 7 j</>} />
          ) : (
            <StatCard icon={<AlertTriangle size={20} />} label="Alertes actives" value={fmtNumber(k.alerts_open)} tone="warning"
              delay={180} foot={<>Sur {k.services_total ?? 0} services supervisés</>} />
          )}
        </div>
      )}

      <div className="grid grid-3" style={{ marginBottom: 20 }}>
        {overview.data?.series && can("reports:read") ? (
          <Card title="Incidents sur 14 jours" icon={<Siren size={18} />} subtitle="Créés vs résolus par jour" className="span-2">
            <IncidentTrend data={overview.data.series.incidents_trend_14d} />
          </Card>
        ) : (
          <Card title="Projets par statut" icon={<FolderKanban size={18} />} className="span-2">
            <StatusDonut data={overview.data?.breakdowns.projects_by_status} labels={PROJECT_STATUS} />
          </Card>
        )}
        <Card title="État des services" icon={<Activity size={18} />}
          actions={can("monitoring:read") && <Link to="/supervision" className="btn btn-ghost btn-sm">Détails <ArrowUpRight size={14} /></Link>}>
          <StatusDonut data={overview.data?.breakdowns.services_by_status} labels={SERVICE_STATUS} height={190} />
        </Card>
      </div>

      <div className="grid grid-2" style={{ marginBottom: 20 }}>
        {can("incidents:read") && (
          <Card title="Incidents en cours" icon={<Siren size={18} />} flush
            actions={<Link to="/incidents" className="btn btn-ghost btn-sm">Tous <ArrowUpRight size={14} /></Link>}>
            {incidents.loading ? <Loading rows={4} /> : !incidents.data?.items.length ? (
              <EmptyState icon={<CheckCircle2 size={24} />} title="Aucun incident ouvert" text="Tout fonctionne normalement." />
            ) : (
              <div className="table-wrap"><table className="table"><tbody>
                {incidents.data.items.map((i) => (
                  <tr key={i.id} className="clickable" onClick={() => navigate(`/incidents/${i.id}`)}>
                    <td><div className="cell-main">{i.title}</div><div className="cell-sub mono">{i.reference} · {timeAgo(i.created_at)}</div></td>
                    <td><LabelBadge map={PRIORITY} value={i.severity} /></td>
                    <td><LabelBadge map={SLA_STATE} value={i.sla.state} dot={false} /></td>
                  </tr>
                ))}
              </tbody></table></div>
            )}
          </Card>
        )}
        {can("monitoring:read") && (
          <Card title="Alertes actives" icon={<AlertTriangle size={18} />} flush
            actions={<Link to="/supervision" className="btn btn-ghost btn-sm">Supervision <ArrowUpRight size={14} /></Link>}>
            {alerts.loading ? <Loading rows={4} /> : !alerts.data?.items.length ? (
              <EmptyState icon={<CheckCircle2 size={24} />} title="Aucune alerte active" />
            ) : (
              <div className="table-wrap"><table className="table"><tbody>
                {alerts.data.items.map((a) => (
                  <tr key={a.id}>
                    <td><div className="cell-main">{a.service_name}</div><div className="cell-sub">{a.message}</div></td>
                    <td><LabelBadge map={ALERT_SEVERITY} value={a.severity} /></td>
                    <td className="nowrap faint">{timeAgo(a.created_at)}</td>
                  </tr>
                ))}
              </tbody></table></div>
            )}
          </Card>
        )}
      </div>

      <div className="grid grid-2">
        <Card title="Mes tâches" icon={<FolderKanban size={18} />} flush
          actions={<Link to="/mon-espace" className="btn btn-ghost btn-sm">Mon espace <ArrowUpRight size={14} /></Link>}>
          {myTasks.loading ? <Loading rows={3} /> : !myTasks.data?.length ? (
            <EmptyState title="Aucune tâche en cours" text="Les tâches qui vous sont assignées apparaîtront ici." />
          ) : (
            <div className="table-wrap"><table className="table"><tbody>
              {myTasks.data.slice(0, 6).map((t) => (
                <tr key={t.id}>
                  <td><div className="cell-main">{t.title}</div><div className="cell-sub">{t.project_code} · échéance {fmtDate(t.due_date)}</div></td>
                  <td><LabelBadge map={TASK_STATUS} value={t.status} /></td>
                  <td><LabelBadge map={PRIORITY} value={t.priority} dot={false} /></td>
                </tr>
              ))}
            </tbody></table></div>
          )}
        </Card>
        {overview.data?.series?.availability_by_service?.length ? (
          <Card title="Disponibilité par service (24 h)" icon={<Activity size={18} />}>
            <AvailabilityBars data={overview.data.series.availability_by_service} />
          </Card>
        ) : (
          <Card title="Incidents par statut" icon={<Siren size={18} />}>
            <StatusDonut data={overview.data?.breakdowns.incidents_by_status} labels={INCIDENT_STATUS} />
          </Card>
        )}
      </div>

      {overview.data && (
        <p className="faint" style={{ fontSize: 11.5, marginTop: 18, textAlign: "right" }}>
          Indicateurs générés {timeAgo(overview.data.generated_at)}
          {overview.data.cached && <Badge tone="">cache</Badge>}
        </p>
      )}
    </>
  );
}
