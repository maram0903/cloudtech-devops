import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Pencil, Plus, Search, UserX } from "lucide-react";
import { authApi } from "@/api";
import { ApiError } from "@/api/http";
import { useAuth } from "@/auth/AuthContext";
import { useAsync, useDebounce } from "@/hooks/useAsync";
import { Avatar, Badge, Button, ConfirmDialog, EmptyState, ErrorBox, Field, Input, LabelBadge, Loading, Modal,
  Pagination, Select, useToast } from "@/components/ui";
import type { User } from "@/types";
import { ROLE, options } from "@/utils/labels";
import { fmtDateTime } from "@/utils/format";

const PASSWORD_RULE = /^(?=.*[a-z])(?=.*[A-Z])(?=.*\d).{8,72}$/;
const schema = z.object({
  full_name: z.string().trim().min(2, "2 caractères minimum").max(120),
  email: z.string().email("Adresse e-mail invalide"),
  role: z.enum(["admin", "manager", "technician", "employee"], { message: "Rôle requis" }),
  password: z.string().optional(),
  is_active: z.boolean(),
});
type FormValues = z.infer<typeof schema>;

function UserForm({ user, onClose, onSaved }: { user: User | null; onClose: () => void; onSaved: () => void }) {
  const toast = useToast();
  const [apiError, setApiError] = useState<ApiError | null>(null);
  const { register, handleSubmit, setError, formState: { errors, isSubmitting } } = useForm<FormValues>({
    resolver: zodResolver(schema.superRefine((v, ctx) => {
      if ((!user || v.password) && !PASSWORD_RULE.test(v.password ?? "")) {
        ctx.addIssue({ code: "custom", path: ["password"], message: "8 caractères min. avec majuscule, minuscule et chiffre" });
      }
    })),
    defaultValues: { full_name: user?.full_name ?? "", email: user?.email ?? "", role: user?.role ?? "employee",
      password: "", is_active: user?.is_active ?? true },
  });

  const submit = async (v: FormValues) => {
    setApiError(null);
    try {
      if (user) {
        await authApi.updateUser(user.id, { full_name: v.full_name, role: v.role, is_active: v.is_active,
          ...(v.password ? { password: v.password } : {}) });
        toast.success("Compte mis à jour");
      } else {
        await authApi.createUser({ full_name: v.full_name, email: v.email, role: v.role, password: v.password });
        toast.success("Compte créé");
      }
      onSaved();
    } catch (e) {
      const err = e as ApiError;
      Object.entries(err.fieldErrors).forEach(([f, m]) => setError(f as keyof FormValues, { message: m }));
      setApiError(err);
    }
  };

  return (
    <Modal open onClose={onClose} title={user ? "Modifier le compte" : "Nouveau compte"}
      subtitle={user ? user.email : "Le compte pourra se connecter immédiatement."}
      footer={<><Button variant="ghost" onClick={onClose}>Annuler</Button>
        <Button variant="primary" loading={isSubmitting} onClick={handleSubmit(submit)}>Enregistrer</Button></>}>
      <form className="stack" onSubmit={handleSubmit(submit)}>
        <ErrorBox error={apiError} />
        <div className="form-grid">
          <Field label="Nom complet" required error={errors.full_name?.message}>
            <Input invalid={!!errors.full_name} {...register("full_name")} />
          </Field>
          <Field label="E-mail" required error={errors.email?.message}>
            <Input type="email" disabled={!!user} invalid={!!errors.email} {...register("email")} />
          </Field>
          <Field label="Rôle" required error={errors.role?.message}>
            <Select options={options(ROLE)} invalid={!!errors.role} {...register("role")} />
          </Field>
          <Field label={user ? "Nouveau mot de passe" : "Mot de passe"} required={!user} error={errors.password?.message}
            hint={user ? "Laisser vide pour conserver l'actuel" : undefined}>
            <Input type="password" autoComplete="new-password" invalid={!!errors.password} {...register("password")} />
          </Field>
          {user && (
            <label className="checkbox full"><input type="checkbox" {...register("is_active")} /> Compte actif</label>
          )}
        </div>
      </form>
    </Modal>
  );
}

export default function UsersTab() {
  const { can, user: me } = useAuth();
  const toast = useToast();
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [role, setRole] = useState("");
  const [editing, setEditing] = useState<User | null | "new">(null);
  const [toDeactivate, setToDeactivate] = useState<User | null>(null);
  const q = useDebounce(search);
  const users = useAsync(() => authApi.users({ page, size: 10, search: q, role }), [page, q, role]);
  const manage = can("users:manage");

  return (
    <div className="card card-flush">
      <div className="toolbar">
        <div className="input-icon"><Search size={16} />
          <Input placeholder="Nom ou e-mail…" value={search} onChange={(e) => { setSearch(e.target.value); setPage(1); }} />
        </div>
        <Select value={role} onChange={(e) => { setRole(e.target.value); setPage(1); }} options={options(ROLE)} placeholder="Tous les rôles" />
        <div className="grow" />
        {manage && <Button variant="primary" icon={<Plus size={16} />} onClick={() => setEditing("new")}>Nouveau compte</Button>}
      </div>
      {users.error && <div style={{ padding: 18 }}><ErrorBox error={users.error} onRetry={users.reload} /></div>}
      {users.loading && !users.data ? <Loading rows={6} /> : !users.data?.items.length ? (
        <EmptyState title="Aucun compte trouvé" text="Modifiez vos filtres de recherche." />
      ) : (
        <>
          <div className="table-wrap"><table className="table">
            <thead><tr><th>Utilisateur</th><th>Rôle</th><th>Statut</th><th>Dernière connexion</th><th /></tr></thead>
            <tbody>
              {users.data.items.map((u) => (
                <tr key={u.id}>
                  <td><div className="row"><Avatar name={u.full_name} />
                    <div><div className="cell-main">{u.full_name}</div><div className="cell-sub">{u.email}</div></div></div></td>
                  <td><LabelBadge map={ROLE} value={u.role} dot={false} /></td>
                  <td>{u.is_active ? <Badge tone="success" dot>Actif</Badge> : <Badge dot>Désactivé</Badge>}</td>
                  <td className="muted nowrap">{fmtDateTime(u.last_login_at)}</td>
                  <td style={{ textAlign: "right" }}>
                    {manage && <div className="row" style={{ justifyContent: "flex-end", gap: 4 }}>
                      <Button size="sm" variant="ghost" iconOnly icon={<Pencil size={15} />} onClick={() => setEditing(u)} aria-label="Modifier" />
                      {u.is_active && u.id !== me?.id && (
                        <Button size="sm" variant="ghost" iconOnly icon={<UserX size={15} />} onClick={() => setToDeactivate(u)} aria-label="Désactiver" />
                      )}
                    </div>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table></div>
          <Pagination page={users.data.page} pages={users.data.pages} total={users.data.total} onChange={setPage} />
        </>
      )}
      {editing && <UserForm user={editing === "new" ? null : editing} onClose={() => setEditing(null)}
        onSaved={() => { setEditing(null); users.reload(); }} />}
      <ConfirmDialog open={!!toDeactivate} danger title="Désactiver le compte"
        text={<>Le compte <b>{toDeactivate?.full_name}</b> ne pourra plus se connecter. Cette action est réversible.</>}
        confirmLabel="Désactiver" onClose={() => setToDeactivate(null)}
        onConfirm={async () => {
          try {
            await authApi.deactivateUser(toDeactivate!.id);
            toast.success("Compte désactivé");
            users.reload();
          } catch (e) { toast.error(e); }
          setToDeactivate(null);
        }} />
    </div>
  );
}
