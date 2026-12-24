import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { CalendarClock, CheckSquare, FolderKanban, Plus, Search, Users } from "lucide-react";
import { adminApi, projectApi } from "@/api";
import { useAuth } from "@/auth/AuthContext";
import { useAsync, useDebounce } from "@/hooks/useAsync";
import { Badge, Button, Card, EmptyState, ErrorBox, Input, LabelBadge, Loading, PageHeader, Pagination, Progress,
  Select } from "@/components/ui";
import { PRIORITY, PROJECT_STATUS, options } from "@/utils/labels";
import { fmtDate } from "@/utils/format";
import { ProjectForm } from "./ProjectForm";

export default function ProjectsPage() {
  const { can } = useAuth();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState(params.get("search") ?? "");
  const [status, setStatus] = useState("");
  const [priority, setPriority] = useState("");
  const [mine, setMine] = useState(false);
  const [creating, setCreating] = useState(false);
  const q = useDebounce(search);
  const list = useAsync(() => projectApi.list({ page, size: 9, search: q, status, priority, mine }), [page, q, status, priority, mine]);
  const departments = useAsync(() => adminApi.departments(), []);

  return (
    <>
      <PageHeader eyebrow="Pilotage" title="Projets" accent="& tâches"
        description="Suivi des projets, de l'avancement, des échéances et des affectations."
        actions={can("projects:write") && <Button variant="primary" icon={<Plus size={16} />} onClick={() => setCreating(true)}>Nouveau projet</Button>} />

      <div className="card card-flush" style={{ marginBottom: 20 }}>
        <div className="toolbar" style={{ borderBottom: "none" }}>
          <div className="input-icon"><Search size={16} />
            <Input placeholder="Nom ou code du projet…" value={search} onChange={(e) => { setSearch(e.target.value); setPage(1); }} />
          </div>
          <Select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }} placeholder="Tous les statuts" options={options(PROJECT_STATUS)} />
          <Select value={priority} onChange={(e) => { setPriority(e.target.value); setPage(1); }} placeholder="Toutes priorités" options={options(PRIORITY)} />
          <label className="checkbox"><input type="checkbox" checked={mine} onChange={(e) => { setMine(e.target.checked); setPage(1); }} /> Mes projets</label>
        </div>
      </div>

      <ErrorBox error={list.error} onRetry={list.reload} />
      {list.loading && !list.data ? <Loading /> : !list.data?.items.length ? (
        <Card><EmptyState icon={<FolderKanban size={24} />} title="Aucun projet" text="Aucun projet ne correspond à ces critères." /></Card>
      ) : (
        <>
          <div className="grid grid-3">
            {list.data.items.map((p, i) => (
              <div key={p.id} className="card card-interactive fade-up" style={{ animationDelay: `${i * 40}ms` }}
                onClick={() => navigate(`/projets/${p.id}`)}>
                <div className="row-between">
                  <span className="mono accent" style={{ fontWeight: 700 }}>{p.code}</span>
                  <LabelBadge map={PROJECT_STATUS} value={p.status} />
                </div>
                <h3 style={{ fontSize: 16.5, margin: "12px 0 6px", lineHeight: 1.3 }}>{p.name}</h3>
                <p className="muted" style={{ fontSize: 12.5, minHeight: 38, display: "-webkit-box", WebkitLineClamp: 2, WebkitBoxOrient: "vertical", overflow: "hidden" }}>
                  {p.description || "—"}
                </p>
                <div style={{ margin: "16px 0 8px" }} className="row-between">
                  <span className="field-label">Avancement</span><b style={{ fontSize: 13 }}>{p.progress} %</b>
                </div>
                <Progress value={p.progress} />
                <div className="row-between" style={{ marginTop: 16, fontSize: 12, color: "var(--text-2)" }}>
                  <span className="row" style={{ gap: 6 }}><CheckSquare size={14} />{p.done_count}/{p.task_count}</span>
                  <span className="row" style={{ gap: 6 }}><Users size={14} />{p.member_count}</span>
                  <span className="row" style={{ gap: 6, color: p.overdue ? "var(--danger)" : undefined }}>
                    <CalendarClock size={14} />{fmtDate(p.due_date)}
                  </span>
                  <LabelBadge map={PRIORITY} value={p.priority} dot={false} />
                </div>
                {p.overdue && <div style={{ marginTop: 12 }}><Badge tone="danger" dot>Échéance dépassée</Badge></div>}
              </div>
            ))}
          </div>
          <div className="card card-flush" style={{ marginTop: 20 }}>
            <Pagination page={list.data.page} pages={list.data.pages} total={list.data.total} onChange={setPage} />
          </div>
        </>
      )}

      {creating && <ProjectForm project={null} departments={departments.data ?? []} onClose={() => setCreating(false)}
        onSaved={(p) => { setCreating(false); navigate(`/projets/${p.id}`); }} />}
    </>
  );
}
