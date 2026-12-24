import { useState } from "react";
import { Link } from "react-router-dom";
import { Activity, AlertTriangle, Check, CheckCheck, Plus, Radio, Search, Server } from "lucide-react";
import { monitoringApi } from "@/api";
import { useAuth } from "@/auth/AuthContext";
import { useAsync, useDebounce } from "@/hooks/useAsync";
import { Button, Card, EmptyState, ErrorBox, Field, Input, LabelBadge, Loading, Modal, PageHeader, Pagination, Select,
  StatCard, Tabs, useToast } from "@/components/ui";
import type { MonitoredService } from "@/types";
import { ALERT_SEVERITY, ALERT_STATUS, ALERT_TYPE, SERVICE_STATUS, SERVICE_TYPE, options } from "@/utils/labels";
import { fmtNumber, timeAgo } from "@/utils/format";
import { ServiceDetail } from "./ServiceDetail";

function NewService({ onClose, onSaved }: { onClose: () => void; onSaved: () => void }) {
  const toast = useToast();
  const [f, setF] = useState({ name: "", type: "api", endpoint: "", environment: "production", owner_team: "",
    latency_threshold_ms: 800, cpu_threshold: 85, memory_threshold: 90 });
  const [saving, setSaving] = useState(false);
  const set = (k: string, v: unknown) => setF((x) => ({ ...x, [k]: v }));
  const valid = f.name.trim().length >= 2 && f.endpoint.trim().length >= 3;
  return (
    <Modal open onClose={onClose} title="Superviser un nouveau service"
      footer={<><Button variant="ghost" onClick={onClose}>Annuler</Button>
        <Button variant="primary" disabled={!valid} loading={saving} onClick={async () => {
          setSaving(true);
          try { await monitoringApi.createService({ ...f, owner_team: f.owner_team || null }); toast.success("Service ajouté à la supervision"); onSaved(); }
          catch (e) { toast.error(e); }
          setSaving(false);
        }}>Ajouter</Button></>}>
      <div className="form-grid">
        <Field label="Nom" required><Input value={f.name} onChange={(e) => set("name", e.target.value)} /></Field>
        <Field label="Type"><Select value={f.type} onChange={(e) => set("type", e.target.value)}
          options={Object.entries(SERVICE_TYPE).map(([value, label]) => ({ value, label }))} /></Field>
        <Field label="Point de contrôle (URL, hôte…)" required className="full"><Input value={f.endpoint} onChange={(e) => set("endpoint", e.target.value)} /></Field>
        <Field label="Environnement"><Select value={f.environment} onChange={(e) => set("environment", e.target.value)}
          options={[{ value: "production", label: "Production" }, { value: "staging", label: "Recette" }, { value: "development", label: "Développement" }]} /></Field>
        <Field label="Équipe responsable"><Input value={f.owner_team} onChange={(e) => set("owner_team", e.target.value)} /></Field>
        <Field label="Seuil latence (ms)"><Input type="number" min={1} value={f.latency_threshold_ms} onChange={(e) => set("latency_threshold_ms", Number(e.target.value))} /></Field>
        <Field label="Seuil CPU (%)"><Input type="number" min={10} max={100} value={f.cpu_threshold} onChange={(e) => set("cpu_threshold", Number(e.target.value))} /></Field>
      </div>
    </Modal>
  );
}

function AlertsTable() {
  const { can } = useAuth();
  const toast = useToast();
  const [page, setPage] = useState(1);
  const [status, setStatus] = useState("");
  const [severity, setSeverity] = useState("");
  const alerts = useAsync(() => monitoringApi.alerts({ page, size: 12, status, severity }), [page, status, severity], { pollMs: 20000 });
  const update = async (id: number, s: "acknowledged" | "resolved") => {
    try { await monitoringApi.updateAlert(id, s); toast.success(s === "resolved" ? "Alerte résolue" : "Alerte acquittée"); alerts.reload(); }
    catch (e) { toast.error(e); }
  };
  return (
    <div className="card card-flush fade-up">
      <div className="toolbar">
        <Select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }} placeholder="Tous les états" options={options(ALERT_STATUS)} />
        <Select value={severity} onChange={(e) => { setSeverity(e.target.value); setPage(1); }} placeholder="Toutes sévérités" options={options(ALERT_SEVERITY)} />
      </div>
      {alerts.loading && !alerts.data ? <Loading rows={6} /> : !alerts.data?.items.length ? (
        <EmptyState icon={<CheckCheck size={24} />} title="Aucune alerte" />
      ) : (
        <>
          <div className="table-wrap"><table className="table">
            <thead><tr><th>Service</th><th>Type</th><th>Sévérité</th><th>État</th><th>Incident</th><th>Date</th><th /></tr></thead>
            <tbody>
              {alerts.data.items.map((a) => (
                <tr key={a.id}>
                  <td><div className="cell-main">{a.service_name}</div><div className="cell-sub">{a.message}</div></td>
                  <td className="nowrap">{ALERT_TYPE[a.type] ?? a.type}</td>
                  <td><LabelBadge map={ALERT_SEVERITY} value={a.severity} /></td>
                  <td><LabelBadge map={ALERT_STATUS} value={a.status} dot={false} /></td>
                  <td>{a.incident_id ? <Link to={`/incidents/${a.incident_id}`} className="mono">{a.incident_ref}</Link> : <span className="faint">—</span>}</td>
                  <td className="nowrap faint">{timeAgo(a.created_at)}</td>
                  <td style={{ textAlign: "right" }}>
                    {can("monitoring:write") && a.status !== "resolved" && (
                      <div className="row" style={{ justifyContent: "flex-end", gap: 4 }}>
                        {a.status === "open" && <Button size="sm" variant="ghost" icon={<Check size={14} />} onClick={() => update(a.id, "acknowledged")}>Acquitter</Button>}
                        <Button size="sm" variant="ghost" icon={<CheckCheck size={14} />} onClick={() => update(a.id, "resolved")}>Résoudre</Button>
                      </div>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table></div>
          <Pagination page={alerts.data.page} pages={alerts.data.pages} total={alerts.data.total} onChange={setPage} />
        </>
      )}
    </div>
  );
}

export default function MonitoringPage() {
  const { can } = useAuth();
  const [tab, setTab] = useState<"services" | "alerts">("services");
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [selected, setSelected] = useState<MonitoredService | null>(null);
  const [creating, setCreating] = useState(false);
  const q = useDebounce(search);
  const services = useAsync(() => monitoringApi.services({ search: q, status }), [q, status], { pollMs: 15000 });

  const all = services.data ?? [];
  const count = (s: string) => all.filter((x) => x.status === s).length;
  const avail = all.length ? all.reduce((s, x) => s + Number(x.availability_24h ?? 0), 0) / all.length : null;

  return (
    <>
      <PageHeader eyebrow="Opérations IT" title="Supervision" accent="des services"
        description="Inventaire des services supervisés, état en temps réel, métriques et alertes techniques."
        actions={can("monitoring:write") && <Button variant="primary" icon={<Plus size={16} />} onClick={() => setCreating(true)}>Ajouter un service</Button>} />

      <div className="grid grid-4" style={{ marginBottom: 20 }}>
        <StatCard icon={<Server size={20} />} label="Services supervisés" value={all.length} />
        <StatCard icon={<Activity size={20} />} label="Opérationnels" value={count("up")} tone="success" delay={60} />
        <StatCard icon={<AlertTriangle size={20} />} label="Dégradés / indisponibles" value={`${count("degraded")} / ${count("down")}`}
          tone={count("down") ? "danger" : "warning"} delay={120} />
        <StatCard icon={<Radio size={20} />} label="Disponibilité moyenne (24 h)" value={fmtNumber(avail, 2)} unit="%" tone="info" delay={180} />
      </div>

      <div className="row-between wrap" style={{ marginBottom: 18 }}>
        <Tabs value={tab} onChange={setTab} items={[
          { value: "services", label: "Services", icon: <Server size={15} /> },
          { value: "alerts", label: "Alertes", icon: <AlertTriangle size={15} /> },
        ]} />
        {tab === "services" && (
          <div className="row">
            <div className="input-icon" style={{ width: 240 }}><Search size={16} />
              <Input placeholder="Rechercher un service…" value={search} onChange={(e) => setSearch(e.target.value)} /></div>
            <Select style={{ width: 170 }} value={status} onChange={(e) => setStatus(e.target.value)} placeholder="Tous les états" options={options(SERVICE_STATUS)} />
          </div>
        )}
      </div>

      {tab === "alerts" ? <AlertsTable /> : (
        <>
          <ErrorBox error={services.error} onRetry={services.reload} />
          {services.loading && !services.data ? <Loading /> : !all.length ? (
            <Card><EmptyState icon={<Server size={24} />} title="Aucun service" /></Card>
          ) : (
            <div className="grid grid-4">
              {all.map((s, i) => (
                <div key={s.id} className="card svc-card card-interactive fade-up" style={{ animationDelay: `${i * 30}ms` }} onClick={() => setSelected(s)}>
                  <div className="row-between">
                    <div className="row" style={{ gap: 10, minWidth: 0 }}>
                      <span className={`svc-status ${s.status}`} />
                      <b className="truncate" style={{ fontSize: 14 }}>{s.name}</b>
                    </div>
                    {s.open_alerts > 0 && <span className="badge badge-danger">{s.open_alerts}</span>}
                  </div>
                  <div className="cell-sub" style={{ marginTop: 6 }}>{SERVICE_TYPE[s.type] ?? s.type} · {s.owner_team ?? "—"}</div>
                  <div className="svc-metrics">
                    <div className="svc-metric"><span>Latence</span><b>{s.last_metric?.available === false ? "—" : `${s.last_metric?.latency_ms ?? "—"}`}<small className="faint"> ms</small></b></div>
                    <div className="svc-metric"><span>CPU</span><b>{fmtNumber(s.last_metric?.cpu_percent, 0)}<small className="faint"> %</small></b></div>
                    <div className="svc-metric"><span>Dispo.</span><b>{fmtNumber(s.availability_24h, 1)}<small className="faint"> %</small></b></div>
                  </div>
                  <div className="row-between" style={{ marginTop: 12 }}>
                    <LabelBadge map={SERVICE_STATUS} value={s.status} />
                    <span className="faint" style={{ fontSize: 11 }}>{timeAgo(s.last_check_at)}</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </>
      )}

      {selected && <ServiceDetail service={all.find((s) => s.id === selected.id) ?? selected} onClose={() => setSelected(null)} onChanged={services.reload} />}
      {creating && <NewService onClose={() => setCreating(false)} onSaved={() => { setCreating(false); services.reload(); }} />}
    </>
  );
}
