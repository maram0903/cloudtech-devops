import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Plus, Trash2 } from "lucide-react";
import { employeeApi } from "@/api";
import { ApiError } from "@/api/http";
import { Button, ErrorBox, Field, Input, Modal, Select, useToast } from "@/components/ui";
import type { Department, Employee, Skill, Team } from "@/types";
import { EMPLOYEE_STATUS, options } from "@/utils/labels";
import { clean, toDateInput } from "@/utils/format";

const schema = z.object({
  first_name: z.string().trim().min(1, "Prénom requis").max(60),
  last_name: z.string().trim().min(1, "Nom requis").max(60),
  email: z.string().email("Adresse e-mail invalide"),
  phone: z.string().regex(/^$|^[+0-9 ().-]{6,30}$/, "Numéro invalide"),
  job_title: z.string().trim().min(2, "Poste requis").max(100),
  department_id: z.string(),
  team_id: z.string(),
  hire_date: z.string(),
  status: z.enum(["active", "on_leave", "inactive"]),
});
type FormValues = z.infer<typeof schema>;

export function EmployeeForm({ employee, departments, teams, skills, onClose, onSaved }: {
  employee: Employee | null; departments: Department[]; teams: Team[]; skills: Skill[];
  onClose: () => void; onSaved: () => void;
}) {
  const toast = useToast();
  const [apiError, setApiError] = useState<ApiError | null>(null);
  const [skillRows, setSkillRows] = useState<{ skill_id: number; level: number }[]>(
    employee?.skills.map((s) => ({ skill_id: s.id, level: s.level ?? 3 })) ?? []);
  const { register, handleSubmit, setError, formState: { errors, isSubmitting } } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      first_name: employee?.first_name ?? "", last_name: employee?.last_name ?? "", email: employee?.email ?? "",
      phone: employee?.phone ?? "", job_title: employee?.job_title ?? "",
      department_id: employee?.department_id ? String(employee.department_id) : "",
      team_id: employee?.team_id ? String(employee.team_id) : "", hire_date: toDateInput(employee?.hire_date),
      status: employee?.status ?? "active",
    },
  });

  const submit = async (v: FormValues) => {
    setApiError(null);
    const body = clean({ ...v, department_id: v.department_id ? Number(v.department_id) : null,
      team_id: v.team_id ? Number(v.team_id) : null });
    try {
      const saved = employee ? await employeeApi.update(employee.id, body) : await employeeApi.create(body);
      const uniq = skillRows.filter((r, i, a) => r.skill_id && a.findIndex((x) => x.skill_id === r.skill_id) === i);
      await employeeApi.setSkills(saved.id, uniq);
      toast.success(employee ? "Fiche employé mise à jour" : "Employé créé");
      onSaved();
    } catch (e) {
      const err = e as ApiError;
      Object.entries(err.fieldErrors).forEach(([f, m]) => setError(f as keyof FormValues, { message: m }));
      setApiError(err);
    }
  };

  return (
    <Modal open size="lg" onClose={onClose} title={employee ? `Modifier ${employee.full_name}` : "Nouvel employé"}
      footer={<><Button variant="ghost" onClick={onClose}>Annuler</Button>
        <Button variant="primary" loading={isSubmitting} onClick={handleSubmit(submit)}>Enregistrer</Button></>}>
      <form className="stack" onSubmit={handleSubmit(submit)}>
        <ErrorBox error={apiError} />
        <div className="form-grid">
          <Field label="Prénom" required error={errors.first_name?.message}><Input invalid={!!errors.first_name} {...register("first_name")} /></Field>
          <Field label="Nom" required error={errors.last_name?.message}><Input invalid={!!errors.last_name} {...register("last_name")} /></Field>
          <Field label="E-mail professionnel" required error={errors.email?.message}><Input type="email" invalid={!!errors.email} {...register("email")} /></Field>
          <Field label="Téléphone" error={errors.phone?.message}><Input placeholder="+216 …" invalid={!!errors.phone} {...register("phone")} /></Field>
          <Field label="Poste" required error={errors.job_title?.message}><Input invalid={!!errors.job_title} {...register("job_title")} /></Field>
          <Field label="Date d'embauche"><Input type="date" {...register("hire_date")} /></Field>
          <Field label="Département">
            <Select placeholder="— Aucun —" options={departments.map((d) => ({ value: d.id, label: d.name }))} {...register("department_id")} />
          </Field>
          <Field label="Équipe">
            <Select placeholder="— Aucune —" options={teams.map((t) => ({ value: t.id, label: t.name }))} {...register("team_id")} />
          </Field>
          <Field label="Statut"><Select options={options(EMPLOYEE_STATUS)} {...register("status")} /></Field>
        </div>

        <div>
          <div className="row-between" style={{ marginBottom: 10 }}>
            <span className="field-label">Compétences (niveau 1 à 5)</span>
            <Button size="sm" variant="ghost" icon={<Plus size={14} />} type="button"
              onClick={() => setSkillRows((r) => [...r, { skill_id: skills[0]?.id ?? 0, level: 3 }])}>Ajouter</Button>
          </div>
          <div className="stack-sm">
            {skillRows.length === 0 && <span className="muted" style={{ fontSize: 12.5 }}>Aucune compétence renseignée.</span>}
            {skillRows.map((row, idx) => (
              <div key={idx} className="row">
                <Select className="grow" value={row.skill_id} options={skills.map((s) => ({ value: s.id, label: `${s.name} · ${s.category}` }))}
                  onChange={(e) => setSkillRows((rs) => rs.map((r, i) => (i === idx ? { ...r, skill_id: Number(e.target.value) } : r)))} />
                <Select style={{ width: 120 }} value={row.level} options={[1, 2, 3, 4, 5].map((n) => ({ value: n, label: `Niveau ${n}` }))}
                  onChange={(e) => setSkillRows((rs) => rs.map((r, i) => (i === idx ? { ...r, level: Number(e.target.value) } : r)))} />
                <Button type="button" variant="ghost" iconOnly size="sm" icon={<Trash2 size={15} />} aria-label="Retirer"
                  onClick={() => setSkillRows((rs) => rs.filter((_, i) => i !== idx))} />
              </div>
            ))}
          </div>
        </div>
      </form>
    </Modal>
  );
}
