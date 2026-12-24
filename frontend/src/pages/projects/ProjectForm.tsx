import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { projectApi } from "@/api";
import { ApiError } from "@/api/http";
import { Button, ErrorBox, Field, Input, Modal, Select, Textarea, useToast } from "@/components/ui";
import type { Department, Project } from "@/types";
import { PRIORITY, PROJECT_STATUS, options } from "@/utils/labels";
import { clean, toDateInput } from "@/utils/format";

const schema = z.object({
  code: z.string().trim().min(2, "2 caractères minimum").max(16).regex(/^[A-Za-z0-9-]+$/, "Lettres, chiffres et tirets"),
  name: z.string().trim().min(3, "3 caractères minimum").max(120),
  description: z.string().max(4000),
  status: z.enum(["planned", "active", "on_hold", "completed", "cancelled"]),
  priority: z.enum(["low", "medium", "high", "critical"]),
  start_date: z.string(),
  due_date: z.string(),
  department_id: z.string(),
}).refine((v) => !v.start_date || !v.due_date || v.due_date >= v.start_date,
  { path: ["due_date"], message: "L'échéance doit suivre la date de début" });
type FormValues = z.infer<typeof schema>;

export function ProjectForm({ project, departments, onClose, onSaved }: {
  project: Project | null; departments: Department[]; onClose: () => void; onSaved: (p: Project) => void;
}) {
  const toast = useToast();
  const [apiError, setApiError] = useState<ApiError | null>(null);
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      code: project?.code ?? "", name: project?.name ?? "", description: project?.description ?? "",
      status: project?.status ?? "planned", priority: project?.priority ?? "medium",
      start_date: toDateInput(project?.start_date), due_date: toDateInput(project?.due_date),
      department_id: project?.department_id ? String(project.department_id) : "",
    },
  });
  const submit = async (v: FormValues) => {
    setApiError(null);
    const body = clean({ ...v, department_id: v.department_id ? Number(v.department_id) : null });
    try {
      let saved: Project;
      if (project) {
        const { code: _c, ...rest } = body;
        saved = await projectApi.update(project.id, rest);
      } else {
        saved = await projectApi.create(body);
      }
      toast.success(project ? "Projet mis à jour" : "Projet créé");
      onSaved(saved);
    } catch (e) { setApiError(e as ApiError); }
  };
  return (
    <Modal open size="lg" onClose={onClose} title={project ? "Modifier le projet" : "Nouveau projet"}
      footer={<><Button variant="ghost" onClick={onClose}>Annuler</Button>
        <Button variant="primary" loading={isSubmitting} onClick={handleSubmit(submit)}>Enregistrer</Button></>}>
      <form className="stack" onSubmit={handleSubmit(submit)}>
        <ErrorBox error={apiError} />
        <div className="form-grid">
          <Field label="Code" required error={errors.code?.message}><Input disabled={!!project} placeholder="CT360" invalid={!!errors.code} {...register("code")} /></Field>
          <Field label="Nom du projet" required error={errors.name?.message}><Input invalid={!!errors.name} {...register("name")} /></Field>
          <Field label="Statut"><Select options={options(PROJECT_STATUS)} {...register("status")} /></Field>
          <Field label="Priorité"><Select options={options(PRIORITY)} {...register("priority")} /></Field>
          <Field label="Date de début"><Input type="date" {...register("start_date")} /></Field>
          <Field label="Échéance" error={errors.due_date?.message}><Input type="date" invalid={!!errors.due_date} {...register("due_date")} /></Field>
          <Field label="Département" className="full">
            <Select placeholder="— Aucun —" options={departments.map((d) => ({ value: d.id, label: d.name }))} {...register("department_id")} />
          </Field>
          <Field label="Description" className="full"><Textarea rows={4} {...register("description")} /></Field>
        </div>
      </form>
    </Modal>
  );
}
