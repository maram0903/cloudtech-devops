import { useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Activity, BarChart3, Camera, CheckCircle2, Clock3, FolderKanban, Gauge, ShieldCheck, Siren, Timer, Users } from "lucide-react";
import { adminApi, reportingApi } from "@/api";
import { useAsync } from "@/hooks/useAsync";
import { AvailabilityBars, CHART, IncidentTrend, KpiHistory, StatusDonut } from "@/components/charts";
import { Badge, Button, Card, ErrorBox, Loading, PageHeader, Select, StatCard, useToast } from "@/components/ui";
import { INCIDENT_STATUS, PRIORITY, PROJECT_STATUS, ROLE, SERVICE_NAMES, TASK_STATUS } from "@/utils/labels";
import { fmtMinutes, fmtNumber, timeAgo } from "@/utils/format";

export default function ReportsPage() {
  const toast = useToast();
  const [days, setDays] = useState(30);
  const ov = useAsync(() => reportingApi.overview(true), []);
  const hist = useAsync(() => reportingApi.history(days), [days]);
  const deps = useAsync(() => adminApi.departments(true), []);

  if (ov.loading && !ov.data) return <Loading />;
  if (ov.error) return <ErrorBox error={ov.error} onRetry={ov.reload} />;
  const d = ov.data!;
  const k = d.kpis;
  const depName = (id: number | null) => deps.data?.find((x) => x.id === id)?.code ?? "N/A";
  const byDep = (d.breakdowns.employees_by_department ?? []).map((r) => ({ name: depName(r.department_id), count: r.count }));

  return (
    <>
      <PageHeader eyebrow="Reporting" title="Indicateurs" accent="& rapports"
        description="Projets, incidents, disponibilité et délais de résolution, consolidés depuis les 8 microservices."
        actions={<>
          <Button icon={<Camera size={16} />} onClick={async () => {
            try { await reportingApi.snapshot(); toast.success("Instantané enregistré"); hist.reload(); } catch (e) { toast.error(e); }
          }}>Prendre un instantané</Button>
        </>} />

      <div className="row wrap" style={{ marginBottom: 20, gap: 8 }}>
        {Object.entries(d.sources).map(([s, st]) => (
          <Badge key={s} tone={st === "ok" ? "success" : "danger"} dot>{SERVICE_NAMES[s] ?? s}</Badge>
        ))}
        <span className="faint" style={{ fontSize: 12, marginLeft: 6 }}>Mis à jour {timeAgo(d.generated_at)}</span>
      </div>

      <div className="grid grid-4" style={{ marginBottom: 20 }}>
        <StatCard icon={<Timer size={20} />} label="Temps moyen de résolution (MTTR, 30 j)" value={fmtMinutes(k.mttr_minutes)} tone="info" />
        <StatCard icon={<Clock3 size={20} />} label="Temps moyen de prise en charge (MTTA)" value={fmtMinutes(k.mtta_minutes)} tone="violet" delay={60} />
        <StatCard icon={<ShieldCheck size={20} />} label="Respect des SLA (30 j)" value={fmtNumber(k.sla_compliance, 1)} unit="%" tone="success" delay={120} />
        <StatCard icon={<Gauge size={20} />} label="Disponibilité globale (24 h)" value={fmtNumber(k.availability_24h, 2)} unit="%" delay={180} />
        <StatCard icon={<FolderKanban size={20} />} label="Projets en retard" value={fmtNumber(k.projects_late)} tone="warning" delay={0}
          foot={<>{k.projects_total ?? 0} projets au total</>} />
        <StatCard icon={<CheckCircle2 size={20} />} label="Tâches terminées (7 j)" value={fmtNumber(k.tasks_done_last_7d)} tone="success" delay={60}
          foot={<>{k.tasks_overdue ?? 0} tâche(s) en retard</>} />
        <StatCard icon={<Siren size={20} />} label="Incidents ouverts" value={fmtNumber(k.incidents_open)} tone="danger" delay={120}
          foot={<>{k.incidents_total ?? 0} incidents enregistrés</>} />
        <StatCard icon={<Users size={20} />} label="Effectif" value={fmtNumber(k.employees_total)} tone="info" delay={180}
          foot={<>{k.teams_total ?? 0} équipes · {k.users_active ?? 0} comptes actifs</>} />
      </div>

      <div className="grid grid-3" style={{ marginBottom: 20 }}>
        <Card title="Évolution des incidents (14 j)" icon={<Siren size={18} />} className="span-2">
          <IncidentTrend data={d.series?.incidents_trend_14d ?? []} height={260} />
        </Card>
        <Card title="Incidents ouverts par sévérité" icon={<Siren size={18} />}>
          <StatusDonut data={d.breakdowns.incidents_open_by_severity} labels={PRIORITY} />
        </Card>
      </div>

      <div className="grid grid-3" style={{ marginBottom: 20 }}>
        <Card title="Projets par statut" icon={<FolderKanban size={18} />}><StatusDonut data={d.breakdowns.projects_by_status} labels={PROJECT_STATUS} /></Card>
        <Card title="Tâches par état" icon={<CheckCircle2 size={18} />}><StatusDonut data={d.breakdowns.tasks_by_status} labels={TASK_STATUS} /></Card>
        <Card title="Incidents par état" icon={<Siren size={18} />}><StatusDonut data={d.breakdowns.incidents_by_status} labels={INCIDENT_STATUS} /></Card>
      </div>

      <div className="grid grid-2" style={{ marginBottom: 20 }}>
        <Card title="Disponibilité par service (24 h)" icon={<Activity size={18} />}>
          <AvailabilityBars data={d.series?.availability_by_service ?? []} height={300} />
        </Card>
        <Card title="Effectif par département" icon={<Users size={18} />}
          subtitle={Object.entries(d.breakdowns.users_by_role ?? {}).map(([r, n]) => `${ROLE[r]?.label ?? r} : ${n}`).join(" · ")}>
          <ResponsiveContainer width="100%" height={280}>
            <BarChart data={byDep} margin={{ top: 10, right: 8, left: -18, bottom: 0 }}>
              <CartesianGrid stroke={CHART.grid} vertical={false} />
              <XAxis dataKey="name" stroke={CHART.axis} fontSize={11} tickLine={false} axisLine={false} />
              <YAxis stroke={CHART.axis} fontSize={11} tickLine={false} axisLine={false} allowDecimals={false} />
              <Tooltip cursor={{ fill: "rgba(255,255,255,0.04)" }} contentStyle={{ background: "#1d2b3d", border: "1px solid rgba(255,255,255,0.13)", borderRadius: 10 }} />
              <Bar dataKey="count" name="Employés" radius={[6, 6, 0, 0]} barSize={34}>
                {byDep.map((_, i) => <Cell key={i} fill={i % 2 ? CHART.tealDark : CHART.teal} />)}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </Card>
      </div>

      <Card title="Historique des indicateurs" icon={<BarChart3 size={18} />} subtitle="Un point par jour (dernier instantané de la journée)."
        actions={<Select style={{ width: 140 }} value={days} onChange={(e) => setDays(Number(e.target.value))}
          options={[7, 30, 90].map((n) => ({ value: n, label: `${n} jours` }))} />}>
        {hist.loading ? <Loading /> : (hist.data?.length ?? 0) < 2 ? (
          <p className="muted" style={{ padding: "20px 0" }}>
            L'historique se construit automatiquement (un instantané toutes les 10 minutes). Revenez demain pour voir les tendances,
            ou utilisez « Prendre un instantané ».
          </p>
        ) : (
          <KpiHistory data={hist.data as unknown as Record<string, unknown>[]} lines={[
            { key: "incidents_open", name: "Incidents ouverts", color: CHART.danger },
            { key: "projects_active", name: "Projets actifs", color: CHART.info },
            { key: "alerts_open", name: "Alertes actives", color: CHART.warning },
            { key: "tasks_overdue", name: "Tâches en retard", color: CHART.violet },
          ]} />
        )}
      </Card>
    </>
  );
}
