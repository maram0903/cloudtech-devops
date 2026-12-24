import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Trash2 } from "lucide-react";
import { projectApi } from "@/api";
import { ApiError } from "@/api/http";
import { Button, ErrorBox, Field, Input, Modal, Select, Textarea, useToast } from "@/components/ui";
import type { Member, Task } from "@/types";
import { PRIORITY, TASK_STATUS, options } from "@/utils/labels";
import { toDateInput } from "@/utils/format";

const schema = z.object({
  title: z.string().trim().min(3, "3 caractères minimum").max(160),
  description: z.string().max(4000),
  status: z.enum(["todo", "in_progress", "review", "done"]),
  priority: z.enum(["low", "medium", "high", "critical"]),
  due_date: z.string(),
  estimate_hours: z.string().regex(/^$|^\d+(\.\d)?$/, "Nombre d'heures invalide"),
  assignee_employee_id: z.string(),
});
type FormValues = z.infer<typeof schema>;

export function TaskForm({ projectId, task, members, canManage, onClose, onSaved }: {
  projectId: number; task: Task | null; members: Member[]; canManage: boolean; onClose: () => void; onSaved: () => void;
}) {
  const toast = useToast();
  const [apiError, setApiError] = useState<ApiError | null>(null);
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      title: task?.title ?? "", description: task?.description ?? "", status: task?.status ?? "todo",
      priority: task?.priority ?? "medium", due_date: toDateInput(task?.due_date),
      estimate_hours: task?.estimate_hours != null ? String(task.estimate_hours) : "",
      assignee_employee_id: task?.assignee_employee_id ? String(task.assignee_employee_id) : "",
    },
  });

  const submit = async (v: FormValues) => {
    setApiError(null);
    try {
      if (!canManage && task) {
        await projectApi.updateTask(task.id, { status: v.status });
      } else {
        const body = {
          title: v.title, description: v.description, status: v.status, priority: v.priority,
          due_date: v.due_date || null, estimate_hours: v.estimate_hours ? Number(v.estimate_hours) : null,
          assignee_employee_id: v.assignee_employee_id ? Number(v.assignee_employee_id) : null,
        };
        if (task) await projectApi.updateTask(task.id, body); else await projectApi.createTask(projectId, body);
      }
      toast.success(task ? "Tâche mise à jour" : "Tâche créée");
      onSaved();
    } catch (e) { setApiError(e as ApiError); }
  };

  const ro = !canManage;
  return (
    <Modal open size="lg" onClose={onClose} title={task ? "Tâche" : "Nouvelle tâche"}
      subtitle={ro ? "Vous pouvez faire évoluer l'état de cette tâche." : undefined}
      footer={<>
        {task && canManage && <Button variant="danger" icon={<Trash2 size={15} />} style={{ marginRight: "auto" }}
          onClick={async () => { try { await projectApi.deleteTask(task.id); toast.success("Tâche supprimée"); onSaved(); } catch (e) { toast.error(e); } }}>
          Supprimer</Button>}
        <Button variant="ghost" onClick={onClose}>Annuler</Button>
        <Button variant="primary" loading={isSubmitting} onClick={handleSubmit(submit)}>Enregistrer</Button>
      </>}>
      <form className="stack" onSubmit={handleSubmit(submit)}>
        <ErrorBox error={apiError} />
        <div className="form-grid">
          <Field label="Titre" required className="full" error={errors.title?.message}>
            <Input disabled={ro} invalid={!!errors.title} {...register("title")} />
          </Field>
          <Field label="État"><Select options={options(TASK_STATUS)} {...register("status")} /></Field>
          <Field label="Priorité"><Select disabled={ro} options={options(PRIORITY)} {...register("priority")} /></Field>
          <Field label="Assignée à">
            <Select disabled={ro} placeholder="— Non assignée —"
              options={members.map((m) => ({ value: m.employee_id, label: `${m.member_name} · ${m.role}` }))}
              {...register("assignee_employee_id")} />
          </Field>
          <Field label="Échéance"><Input type="date" disabled={ro} {...register("due_date")} /></Field>
          <Field label="Estimation (heures)" error={errors.estimate_hours?.message}>
            <Input disabled={ro} inputMode="decimal" {...register("estimate_hours")} />
          </Field>
          <Field label="Description" className="full"><Textarea disabled={ro} rows={4} {...register("description")} /></Field>
        </div>
        {!members.length && canManage && <p className="field-hint">Ajoutez des membres au projet pour pouvoir leur assigner des tâches.</p>}
      </form>
    </Modal>
  );
}
