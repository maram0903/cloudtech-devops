import { useState } from "react";
import { Link } from "react-router-dom";
import { Cpu, Gauge, MemoryStick, PlugZap, RotateCcw, Timer, Zap } from "lucide-react";
import { monitoringApi } from "@/api";
import { useAuth } from "@/auth/AuthContext";
import { useAsync } from "@/hooks/useAsync";
import { CHART, MetricLine } from "@/components/charts";
import { Button, LabelBadge, Loading, Modal, Select, useToast } from "@/components/ui";
import type { MonitoredService } from "@/types";
import { SERVICE_STATUS, SERVICE_TYPE } from "@/utils/labels";
import { fmtDateTime, fmtNumber } from "@/utils/format";

const SCENARIOS = [
  { value: "outage", label: "Panne totale", icon: <PlugZap size={15} /> },
  { value: "latency", label: "Latence élevée", icon: <Timer size={15} /> },
  { value: "cpu", label: "Saturation CPU", icon: <Cpu size={15} /> },
  { value: "recover", label: "Rétablissement", icon: <RotateCcw size={15} /> },
];

export function ServiceDetail({ service, onClose, onChanged }: { service: MonitoredService; onClose: () => void; onChanged: () => void }) {
  const { can } = useAuth();
  const toast = useToast();
  const [hours, setHours] = useState(6);
  const [busy, setBusy] = useState<string | null>(null);
  const metrics = useAsync(() => monitoringApi.metrics(service.id, hours), [service.id, hours], { pollMs: 15000 });
  const rows = (metrics.data ?? []).map((m) => ({ ...m, cpu_percent: m.cpu_percent !== null ? Number(m.cpu_percent) : null,
    memory_percent: m.memory_percent !== null ? Number(m.memory_percent) : null }));

  const simulate = async (scenario: string) => {
    setBusy(scenario);
    try {
      const r = await monitoringApi.simulate(service.id, scenario);
      const inc = r.new_alerts.find((a) => a.incident_ref);
      toast.success(inc ? `Alerte créée — incident ${inc.incident_ref} ouvert automatiquement`
        : r.new_alerts.length ? `${r.new_alerts.length} alerte(s) déclenchée(s)` : "Mesure enregistrée");
      onChanged();
      metrics.reload();
    } catch (e) { toast.error(e); }
    setBusy(null);
  };

  return (
    <Modal open size="lg" onClose={onClose} title={service.name}
      subtitle={<span className="mono">{service.endpoint}</span>}>
      <div className="row wrap" style={{ marginBottom: 18 }}>
        <LabelBadge map={SERVICE_STATUS} value={service.status} />
        <span className="badge">{SERVICE_TYPE[service.type] ?? service.type}</span>
        <span className="badge">{service.environment}</span>
        {service.owner_team && <span className="badge badge-teal">{service.owner_team}</span>}
        <div className="grow" />
        <Select style={{ width: 150 }} value={hours} onChange={(e) => setHours(Number(e.target.value))}
          options={[1, 6, 24, 72].map((h) => ({ value: h, label: `${h} dernière${h > 1 ? "s" : ""} heure${h > 1 ? "s" : ""}` }))} />
      </div>

      <div className="grid grid-3" style={{ gap: 12, marginBottom: 18 }}>
        <div className="svc-metric"><span>Disponibilité 24 h</span><b>{fmtNumber(service.availability_24h, 2)} %</b></div>
        <div className="svc-metric"><span>Seuil latence</span><b>{service.latency_threshold_ms} ms</b></div>
        <div className="svc-metric"><span>Dernière mesure</span><b style={{ fontSize: 13 }}>{fmtDateTime(service.last_check_at)}</b></div>
      </div>

      {metrics.loading && !metrics.data ? <Loading /> : (
        <div className="stack">
          <div><div className="field-label row" style={{ gap: 6, marginBottom: 6 }}><Gauge size={14} /> Latence (ms)</div>
            <MetricLine data={rows} dataKey="latency_ms" name="Latence" unit=" ms" threshold={service.latency_threshold_ms} /></div>
          <div className="grid grid-2" style={{ gap: 16 }}>
            <div><div className="field-label row" style={{ gap: 6, marginBottom: 6 }}><Cpu size={14} /> CPU (%)</div>
              <MetricLine data={rows} dataKey="cpu_percent" name="CPU" unit=" %" color={CHART.info} height={150} threshold={service.cpu_threshold} /></div>
            <div><div className="field-label row" style={{ gap: 6, marginBottom: 6 }}><MemoryStick size={14} /> Mémoire (%)</div>
              <MetricLine data={rows} dataKey="memory_percent" name="Mémoire" unit=" %" color={CHART.violet} height={150} threshold={service.memory_threshold} /></div>
          </div>
        </div>
      )}

      {can("monitoring:write") && (
        <>
          <div className="divider" />
          <div className="field-label row" style={{ gap: 6, marginBottom: 10 }}><Zap size={14} /> Simulation de scénarios (démonstration)</div>
          <div className="row wrap" style={{ gap: 8 }}>
            {SCENARIOS.map((s) => (
              <Button key={s.value} size="sm" variant={s.value === "recover" ? "secondary" : "danger"} icon={s.icon}
                loading={busy === s.value} disabled={!!busy} onClick={() => simulate(s.value)}>{s.label}</Button>
            ))}
            <Link to="/incidents" className="btn btn-ghost btn-sm">Voir les incidents</Link>
          </div>
        </>
      )}
    </Modal>
  );
}
