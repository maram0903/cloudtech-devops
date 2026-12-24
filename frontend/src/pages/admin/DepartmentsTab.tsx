import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Archive, Building2, MapPin, Pencil, Plus, UserRound } from "lucide-react";
import { adminApi } from "@/api";
import { ApiError } from "@/api/http";
import { useAuth } from "@/auth/AuthContext";
import { useAsync } from "@/hooks/useAsync";
import { Badge, Button, Card, ConfirmDialog, EmptyState, ErrorBox, Field, Input, Loading, Modal, Textarea,
  useToast } from "@/components/ui";
import type { Department } from "@/types";
import { clean } from "@/utils/format";

const schema = z.object({
  code: z.string().trim().min(2, "2 caractères minimum").max(12).regex(/^[A-Za-z0-9_-]+$/, "Lettres, chiffres, - et _"),
  name: z.string().trim().min(2, "2 caractères minimum").max(100),
  description: z.string().max(1000),
  head_name: z.string().max(120),
  location: z.string().max(120),
});
type FormValues = z.infer<typeof schema>;

function DepartmentForm({ dep, onClose, onSaved }: { dep: Department | null; onClose: () => void; onSaved: () => void }) {
  const toast = useToast();
  const [apiError, setApiError] = useState<ApiError | null>(null);
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { code: dep?.code ?? "", name: dep?.name ?? "", description: dep?.description ?? "",
      head_name: dep?.head_name ?? "", location: dep?.location ?? "" },
  });
  const submit = async (v: FormValues) => {
    setApiError(null);
    try {
      if (dep) {
        const { code: _code, ...rest } = v;
        await adminApi.updateDepartment(dep.id, clean(rest));
      } else {
        await adminApi.createDepartment(clean(v));
      }
      toast.success(dep ? "Département mis à jour" : "Département créé");
      onSaved();
    } catch (e) { setApiError(e as ApiError); }
  };
  return (
    <Modal open onClose={onClose} title={dep ? "Modifier le département" : "Nouveau département"}
      footer={<><Button variant="ghost" onClick={onClose}>Annuler</Button>
        <Button variant="primary" loading={isSubmitting} onClick={handleSubmit(submit)}>Enregistrer</Button></>}>
      <form className="stack" onSubmit={handleSubmit(submit)}>
        <ErrorBox error={apiError} />
        <div className="form-grid">
          <Field label="Code" required error={errors.code?.message}><Input disabled={!!dep} placeholder="DSI" {...register("code")} /></Field>
          <Field label="Nom" required error={errors.name?.message}><Input {...register("name")} /></Field>
          <Field label="Responsable" error={errors.head_name?.message}><Input {...register("head_name")} /></Field>
          <Field label="Localisation" error={errors.location?.message}><Input {...register("location")} /></Field>
          <Field label="Description" className="full" error={errors.description?.message}><Textarea rows={3} {...register("description")} /></Field>
        </div>
      </form>
    </Modal>
  );
}

export default function DepartmentsTab() {
  const { can } = useAuth();
  const toast = useToast();
  const deps = useAsync(() => adminApi.departments(), []);
  const [editing, setEditing] = useState<Department | null | "new">(null);
  const [archiving, setArchiving] = useState<Department | null>(null);
  const manage = can("departments:manage");

  if (deps.loading && !deps.data) return <Loading />;
  return (
    <div className="stack">
      <ErrorBox error={deps.error} onRetry={deps.reload} />
      {manage && <div className="row" style={{ justifyContent: "flex-end" }}>
        <Button variant="primary" icon={<Plus size={16} />} onClick={() => setEditing("new")}>Nouveau département</Button>
      </div>}
      {!deps.data?.length ? <Card><EmptyState icon={<Building2 size={24} />} title="Aucun département" /></Card> : (
        <div className="grid grid-3">
          {deps.data.map((d, i) => (
            <Card key={d.id} className="fade-up">
              <div style={{ animationDelay: `${i * 40}ms` }}>
                <div className="row-between">
                  <Badge tone="teal">{d.code}</Badge>
                  {manage && <div className="row" style={{ gap: 2 }}>
                    <Button size="sm" variant="ghost" iconOnly icon={<Pencil size={15} />} onClick={() => setEditing(d)} aria-label="Modifier" />
                    <Button size="sm" variant="ghost" iconOnly icon={<Archive size={15} />} onClick={() => setArchiving(d)} aria-label="Archiver" />
                  </div>}
                </div>
                <h3 style={{ fontSize: 16, margin: "14px 0 6px" }}>{d.name}</h3>
                <p className="muted" style={{ fontSize: 12.5, minHeight: 38 }}>{d.description || "—"}</p>
                <div className="divider" style={{ margin: "14px 0" }} />
                <div className="stack-sm" style={{ fontSize: 12.5, color: "var(--text-2)" }}>
                  <span className="row" style={{ gap: 8 }}><UserRound size={14} className="accent" />{d.head_name ?? "—"}</span>
                  <span className="row" style={{ gap: 8 }}><MapPin size={14} className="accent" />{d.location ?? "—"}</span>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}
      {editing && <DepartmentForm dep={editing === "new" ? null : editing} onClose={() => setEditing(null)}
        onSaved={() => { setEditing(null); deps.reload(); }} />}
      <ConfirmDialog open={!!archiving} danger title="Archiver le département" confirmLabel="Archiver"
        text={<>Le département <b>{archiving?.name}</b> ne sera plus proposé lors des affectations.</>}
        onClose={() => setArchiving(null)}
        onConfirm={async () => {
          try { await adminApi.archiveDepartment(archiving!.id); toast.success("Département archivé"); deps.reload(); }
          catch (e) { toast.error(e); }
          setArchiving(null);
        }} />
    </div>
  );
}
