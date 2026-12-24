import { useState } from "react";
import { History, Search } from "lucide-react";
import { adminApi } from "@/api";
import { useAsync, useDebounce } from "@/hooks/useAsync";
import { Badge, EmptyState, ErrorBox, Input, Loading, Pagination, Select } from "@/components/ui";
import { SERVICE_NAMES } from "@/utils/labels";
import { fmtDateTime } from "@/utils/format";

const ACTION_TONE: Record<string, string> = {
  create: "success", update: "info", delete: "danger", deactivate: "danger", archive: "warning", login: "teal",
  logout: "", status: "violet", assign: "teal", simulate: "warning", cancel: "danger",
};

export default function AuditTab() {
  const [page, setPage] = useState(1);
  const [service, setService] = useState("");
  const [actor, setActor] = useState("");
  const a = useDebounce(actor);
  const audit = useAsync(() => adminApi.audit({ page, size: 15, service, actor: a }), [page, service, a]);

  return (
    <div className="card card-flush">
      <div className="toolbar">
        <div className="input-icon"><Search size={16} />
          <Input placeholder="Filtrer par auteur…" value={actor} onChange={(e) => { setActor(e.target.value); setPage(1); }} />
        </div>
        <Select value={service} onChange={(e) => { setService(e.target.value); setPage(1); }} placeholder="Tous les services"
          options={Object.entries(SERVICE_NAMES).map(([value, label]) => ({ value, label }))} />
      </div>
      {audit.error && <div style={{ padding: 18 }}><ErrorBox error={audit.error} onRetry={audit.reload} /></div>}
      {audit.loading && !audit.data ? <Loading rows={8} /> : !audit.data?.items.length ? (
        <EmptyState icon={<History size={24} />} title="Aucun événement" />
      ) : (
        <>
          <div className="table-wrap"><table className="table">
            <thead><tr><th>Date</th><th>Service</th><th>Auteur</th><th>Action</th><th>Entité</th><th>Détails</th></tr></thead>
            <tbody>
              {audit.data.items.map((e) => (
                <tr key={e.id}>
                  <td className="nowrap muted">{fmtDateTime(e.ts)}</td>
                  <td><Badge>{SERVICE_NAMES[e.service] ?? e.service}</Badge></td>
                  <td className="cell-main">{e.actor_email}</td>
                  <td><Badge tone={ACTION_TONE[e.action] ?? ""} dot>{e.action}</Badge></td>
                  <td className="mono">{e.entity}{e.entity_id ? ` #${e.entity_id}` : ""}</td>
                  <td className="mono faint truncate" style={{ maxWidth: 280 }} title={JSON.stringify(e.details)}>
                    {Object.keys(e.details ?? {}).length ? JSON.stringify(e.details) : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table></div>
          <Pagination page={audit.data.page} pages={audit.data.pages} total={audit.data.total} onChange={setPage} />
        </>
      )}
    </div>
  );
}
