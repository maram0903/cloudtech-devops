import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { Activity, ArrowRight, BarChart3, FolderKanban, Lock, Mail, ShieldCheck, Siren } from "lucide-react";
import { useAuth } from "@/auth/AuthContext";
import { Button, ErrorBox, Field, Input } from "@/components/ui";
import { Brand } from "@/components/layout/Logo";
import { ApiError } from "@/api/http";

const schema = z.object({
  email: z.string().min(1, "E-mail requis").email("Adresse e-mail invalide"),
  password: z.string().min(1, "Mot de passe requis"),
});
type FormValues = z.infer<typeof schema>;

const DEMO = [
  { email: "admin@cloudtech360.demo", label: "Administratrice", name: "MounaMaram" },
  { email: "manager@cloudtech360.demo", label: "Manager", name: "Karim Trabelsi" },
  { email: "tech@cloudtech360.demo", label: "Technicien IT", name: "Youssef Gharbi" },
  { email: "employee@cloudtech360.demo", label: "Employée", name: "Salma Jaziri" },
];

export default function LoginPage() {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [error, setError] = useState<ApiError | null>(null);
  const { register, handleSubmit, setValue, formState: { errors, isSubmitting } } =
    useForm<FormValues>({ resolver: zodResolver(schema), defaultValues: { email: "", password: "" } });

  if (user) return <Navigate to="/" replace />;

  const onSubmit = async (v: FormValues) => {
    setError(null);
    try {
      await login(v.email, v.password);
      navigate((location.state as { from?: string } | null)?.from ?? "/", { replace: true });
    } catch (e) {
      setError(e as ApiError);
    }
  };

  return (
    <div className="login">
      <section className="login-hero">
        <Brand />
        <div className="fade-up">
          <div className="eyebrow">8 microservices · 1 plateforme</div>
          <h1 style={{ marginTop: 14 }}>Pilotez votre SI <span className="accent">en temps réel</span>.</h1>
          <p>Administration, équipes, projets, supervision et incidents réunis dans une interface unique,
            sécurisée par rôles.</p>
          <div className="login-features">
            <div className="login-feature"><span><ShieldCheck size={18} /></span>Accès par rôles (RBAC)</div>
            <div className="login-feature"><span><Activity size={18} /></span>Supervision & alertes</div>
            <div className="login-feature"><span><Siren size={18} /></span>Incidents & SLA</div>
            <div className="login-feature"><span><FolderKanban size={18} /></span>Projets & tâches</div>
            <div className="login-feature"><span><BarChart3 size={18} /></span>Indicateurs consolidés</div>
          </div>
        </div>
        <p className="faint" style={{ fontSize: 12 }}>© 2026 CloudTech 360 — prototype académique</p>
      </section>

      <section className="login-panel">
        <div className="card login-card fade-up">
          <h2 style={{ fontSize: 24 }}>Connexion</h2>
          <p className="muted" style={{ marginTop: 6, marginBottom: 24 }}>Accédez à votre espace CloudTech 360.</p>
          <form className="stack" onSubmit={handleSubmit(onSubmit)} noValidate>
            <ErrorBox error={error} />
            <Field label="Adresse e-mail" error={errors.email?.message}>
              <div className="input-icon">
                <Mail size={16} />
                <Input type="email" autoComplete="username" placeholder="prenom@entreprise.tn" invalid={!!errors.email}
                  {...register("email")} />
              </div>
            </Field>
            <Field label="Mot de passe" error={errors.password?.message}>
              <div className="input-icon">
                <Lock size={16} />
                <Input type="password" autoComplete="current-password" placeholder="••••••••" invalid={!!errors.password}
                  {...register("password")} />
              </div>
            </Field>
            <Button type="submit" variant="primary" loading={isSubmitting} style={{ height: 46 }}>
              Se connecter <ArrowRight size={16} />
            </Button>
          </form>

          <div className="divider" />
          <p className="field-label" style={{ marginBottom: 10 }}>Comptes de démonstration (mot de passe : CloudTech@2026)</p>
          <div className="demo-accounts">
            {DEMO.map((d) => (
              <button key={d.email} type="button" className="demo-account" onClick={() => {
                setValue("email", d.email, { shouldValidate: true });
                setValue("password", "CloudTech@2026", { shouldValidate: true });
              }}>
                <b>{d.label}</b>{d.name}
              </button>
            ))}
          </div>
        </div>
      </section>
    </div>
  );
}
