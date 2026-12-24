import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Bot, Plus, Search, Siren, UserRound } from "lucide-react";
import { incidentApi, monitoringApi } from "@/api";
import { ApiError } from "@/api/http";
import { useAuth } from "@/auth/AuthContext";
import { useAsync, useDebounce } from "@/hooks/useAsync";
import { Avatar, Button, EmptyState, ErrorBox, Field, Input, LabelBadge, Loading, Modal, PageHeader, Pagination, Select,
  Tabs, Textarea, useToast } from "@/components/ui";
import { INCIDENT_STATUS, PRIORITY, SLA_STATE, options } from "@/utils/labels";
import { fmtMinutes, timeAgo } from "@/utils/format";

const schema = z.object({
  title: z.string().trim().min(5, "5 caractères minimum").max(200),
  description: z.string().max(8000),
  severity: z.enum(["low", "medium", "high", "critical"]),
  service_name: z.string(),
});
type FormValues = z.infer<typeof schema>;

function NewIncident({ onClose, onSaved }: { onClose: () => void; onSaved: (id: number) => void }) {
  const toast = useToast();
  const services = useAsync(() => monitoringApi.services().catch(() => []), []);
  const [apiError, setApiError] = useState<ApiError | null>(null);
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<FormValues>({
    resolver: zodResolver(schema), defaultValues: { title: "", description: "", severity: "medium", service_name: "" },
  });
  const submit = async (v: FormValues) => {
    try {
      const inc = await incidentApi.create({ ...v, service_name: v.service_name || null });
      toast.success(`Incident ${inc.reference} déclaré`);
      onSaved(inc.id);
    } catch (e) { setApiError(e as ApiError); }
  };
  return (
    <Modal open size="lg" onClose={onClose} title="Déclarer un incident" subtitle="Les techniciens seront notifiés immédiatement."
      footer={<><Button variant="ghost" onClick={onClose}>Annuler</Button>
        <Button variant="primary" loading={isSubmitting} onClick={handleSubmit(submit)}>Déclarer</Button></>}>
      <form className="stack" onSubmit={handleSubmit(submit)}>
        <ErrorBox error={apiError} />
        <div className="form-grid">
          <Field label="Titre" required className="full" error={errors.title?.message}>
            <Input placeholder="Ex. : Messagerie inaccessible depuis le VPN" invalid={!!errors.title} {...register("title")} />
          </Field>
          <Field label="Sévérité" required><Select options={options(PRIORITY)} {...register("severity")} /></Field>
          <Field label="Service concerné">
            <Select placeholder="— Non précisé —" options={(services.data ?? []).map((s) => ({ value: s.name, label: s.name }))} {...register("service_name")} />
          </Field>
          <Field label="Description" className="full"><Textarea rows={5} placeholder="Symptômes, impact, actions déjà tentées…" {...register("description")} /></Field>
        </div>
      </form>
    </Modal>
  );
}

type View = "active" | "mine" | "unassigned" | "all";

export default function IncidentsPage() {
  const { can } = useAuth();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [view, setView] = useState<View>("active");
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState(params.get("search") ?? "");
  const [severity, setSeverity] = useState("");
  const [creating, setCreating] = useState(false);
  const q = useDebounce(search);
  const query = {
    page, size: 12, search: q, severity,
    status: view === "all" ? "" : "open,in_progress",
    mine: view === "mine", unassigned: view === "unassigned",
  };
  const list = useAsync(() => incidentApi.list(query), [page, q, severity, view], { pollMs: 20000 });

  return (
    <>
      <PageHeader eyebrow="Opérations IT" title="Gestion" accent="des incidents"
        description="Déclaration, prise en charge, suivi du cycle de vie et respect des SLA."
        actions={can("incidents:write") && <Button variant="primary" icon={<Plus size={16} />} onClick={() => setCreating(true)}>Déclarer un incident</Button>} />

      <div className="row-between wrap" style={{ marginBottom: 18 }}>
        <Tabs value={view} onChange={(v) => { setView(v); setPage(1); }} items={[
          { value: "active", label: "En cours" },
          { value: "mine", label: "Mes incidents", hidden: !can("incidents:assign") },
          { value: "unassigned", label: "Non assignés" },
          { value: "all", label: "Historique complet" },
        ]} />
      </div>

      <div className="card card-flush fade-up">
        <div className="toolbar">
          <div className="input-icon"><Search size={16} />
            <Input placeholder="Référence, titre ou service…" value={search} onChange={(e) => { setSearch(e.target.value); setPage(1); }} />
          </div>
          <Select value={severity} onChange={(e) => { setSeverity(e.target.value); setPage(1); }} placeholder="Toutes sévérités" options={options(PRIORITY)} />
        </div>
        {list.error && <div style={{ padding: 18 }}><ErrorBox error={list.error} onRetry={list.reload} /></div>}
        {list.loading && !list.data ? <Loading rows={8} /> : !list.data?.items.length ? (
          <EmptyState icon={<Siren size={24} />} title="Aucun incident" text="Aucun incident ne correspond à cette vue." />
        ) : (
          <>
            <div className="table-wrap"><table className="table">
              <thead><tr><th>Incident</th><th>Sévérité</th><th>État</th><th>SLA</th><th>Responsable</th><th>Source</th><th>Ouvert</th></tr></thead>
              <tbody>
                {list.data.items.map((i) => (
                  <tr key={i.id} className="clickable" onClick={() => navigate(`/incidents/${i.id}`)}>
                    <td style={{ maxWidth: 380 }}><div className="cell-main truncate">{i.title}</div>
                      <div className="cell-sub"><span className="mono accent">{i.reference}</span>{i.service_name && ` · ${i.service_name}`}</div></td>
                    <td><LabelBadge map={PRIORITY} value={i.severity} /></td>
                    <td><LabelBadge map={INCIDENT_STATUS} value={i.status} dot={false} /></td>
                    <td><LabelBadge map={SLA_STATE} value={i.sla.state} dot={false} />
                      {i.sla.remaining_minutes !== null && i.sla.remaining_minutes >= 0 &&
                        <div className="cell-sub">reste {fmtMinutes(i.sla.remaining_minutes)}</div>}</td>
                    <td>{i.assignee_name ? <span className="row" style={{ gap: 8 }}><Avatar size="sm" name={i.assignee_name} />{i.assignee_name}</span>
                      : <span className="faint">Non assigné</span>}</td>
                    <td>{i.source === "monitoring" ? <span className="row muted" style={{ gap: 6 }}><Bot size={14} />Supervision</span>
                      : <span className="row muted" style={{ gap: 6 }}><UserRound size={14} />Manuel</span>}</td>
                    <td className="nowrap faint">{timeAgo(i.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table></div>
            <Pagination page={list.data.page} pages={list.data.pages} total={list.data.total} onChange={setPage} />
          </>
        )}
      </div>
      {creating && <NewIncident onClose={() => setCreating(false)} onSaved={(id) => navigate(`/incidents/${id}`)} />}
    </>
  );
}
