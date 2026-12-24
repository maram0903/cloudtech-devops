import { forwardRef, useEffect, type ButtonHTMLAttributes, type CSSProperties, type InputHTMLAttributes, type ReactNode,
  type SelectHTMLAttributes, type TextareaHTMLAttributes } from "react";
import { AlertTriangle, ChevronLeft, ChevronRight, Inbox, X } from "lucide-react";
import type { Label } from "@/utils/labels";
import { initials } from "@/utils/format";
import type { ApiError } from "@/api/http";

export { ToastProvider, useToast } from "./Toast";

// ------------------------------------------------------------------ Bouton
interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "secondary" | "ghost" | "danger";
  size?: "sm" | "md";
  icon?: ReactNode;
  loading?: boolean;
  iconOnly?: boolean;
}
export function Button({ variant = "secondary", size = "md", icon, loading, iconOnly, className = "", children,
  disabled, ...rest }: ButtonProps) {
  const cls = ["btn", `btn-${variant}`, size === "sm" && "btn-sm", iconOnly && "btn-icon", className]
    .filter(Boolean).join(" ");
  return (
    <button className={cls} disabled={disabled || loading} {...rest}>
      {loading ? <span className="spinner" style={{ width: 16, height: 16, borderWidth: 2 }} /> : icon}
      {children}
    </button>
  );
}

// ------------------------------------------------------------------ Carte
export function Card({ title, subtitle, icon, actions, children, className = "", flush, onClick }: {
  title?: ReactNode; subtitle?: ReactNode; icon?: ReactNode; actions?: ReactNode; children?: ReactNode;
  className?: string; flush?: boolean; onClick?: () => void;
}) {
  return (
    <section className={`card ${flush ? "card-flush" : ""} ${onClick ? "card-interactive" : ""} ${className}`}
      onClick={onClick}>
      {(title || actions) && (
        <div className="card-header" style={flush ? { padding: "20px 22px 0" } : undefined}>
          <div>
            {title && <h3 className="card-title">{icon}{title}</h3>}
            {subtitle && <p className="card-subtitle">{subtitle}</p>}
          </div>
          {actions && <div className="row">{actions}</div>}
        </div>
      )}
      {children}
    </section>
  );
}

// ------------------------------------------------------------------ Badges
export function Badge({ children, tone = "", dot, live }: { children: ReactNode; tone?: string; dot?: boolean; live?: boolean }) {
  return <span className={`badge ${tone ? `badge-${tone}` : ""} ${dot ? "badge-dot" : ""} ${live ? "badge-live" : ""}`}>{children}</span>;
}
export function LabelBadge({ map, value, dot = true }: { map: Record<string, Label>; value?: string | null; dot?: boolean }) {
  if (!value) return <span className="faint">—</span>;
  const l = map[value] ?? { label: value, tone: "" };
  return <Badge tone={l.tone} dot={dot}>{l.label}</Badge>;
}

// ------------------------------------------------------------------ Champs de formulaire
export function Field({ label, error, hint, required, children, className = "" }: {
  label: string; error?: string; hint?: string; required?: boolean; children: ReactNode; className?: string;
}) {
  return (
    <label className={`field ${className}`}>
      <span className="field-label">{label}{required && <span className="req">*</span>}</span>
      {children}
      {error ? <span className="field-error">{error}</span> : hint ? <span className="field-hint">{hint}</span> : null}
    </label>
  );
}

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement> & { invalid?: boolean }>(
  ({ invalid, className = "", ...rest }, ref) =>
    <input ref={ref} className={`input ${invalid ? "invalid" : ""} ${className}`} {...rest} />,
);
Input.displayName = "Input";

export const Select = forwardRef<HTMLSelectElement, SelectHTMLAttributes<HTMLSelectElement> & {
  invalid?: boolean; options: { value: string | number; label: string }[]; placeholder?: string;
}>(({ invalid, options, placeholder, className = "", ...rest }, ref) => (
  <select ref={ref} className={`select ${invalid ? "invalid" : ""} ${className}`} {...rest}>
    {placeholder !== undefined && <option value="">{placeholder}</option>}
    {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
  </select>
));
Select.displayName = "Select";

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaHTMLAttributes<HTMLTextAreaElement> & { invalid?: boolean }>(
  ({ invalid, className = "", ...rest }, ref) =>
    <textarea ref={ref} className={`textarea ${invalid ? "invalid" : ""} ${className}`} {...rest} />,
);
Textarea.displayName = "Textarea";

export function Switch({ checked, onChange, disabled }: { checked: boolean; onChange: (v: boolean) => void; disabled?: boolean }) {
  return (
    <label className="switch">
      <input type="checkbox" checked={checked} disabled={disabled} onChange={(e) => onChange(e.target.checked)} />
      <span />
    </label>
  );
}

// ------------------------------------------------------------------ Modale
export function Modal({ open, onClose, title, subtitle, children, footer, size = "md" }: {
  open: boolean; onClose: () => void; title: ReactNode; subtitle?: ReactNode; children: ReactNode;
  footer?: ReactNode; size?: "md" | "lg";
}) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);
  if (!open) return null;
  return (
    <div className="modal-backdrop" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className={`modal ${size === "lg" ? "modal-lg" : ""}`} role="dialog" aria-modal="true">
        <div className="modal-header">
          <div>
            <h2 className="modal-title">{title}</h2>
            {subtitle && <p className="card-subtitle">{subtitle}</p>}
          </div>
          <Button variant="ghost" iconOnly size="sm" onClick={onClose} aria-label="Fermer" icon={<X size={18} />} />
        </div>
        <div className="modal-body">{children}</div>
        {footer && <div className="modal-footer">{footer}</div>}
      </div>
    </div>
  );
}

export function ConfirmDialog({ open, title, text, confirmLabel = "Confirmer", danger, loading, onConfirm, onClose }: {
  open: boolean; title: string; text: ReactNode; confirmLabel?: string; danger?: boolean; loading?: boolean;
  onConfirm: () => void; onClose: () => void;
}) {
  return (
    <Modal open={open} onClose={onClose} title={title}
      footer={<>
        <Button variant="ghost" onClick={onClose}>Annuler</Button>
        <Button variant={danger ? "danger" : "primary"} loading={loading} onClick={onConfirm}>{confirmLabel}</Button>
      </>}>
      <p className="muted">{text}</p>
    </Modal>
  );
}

// ------------------------------------------------------------------ États
export const Spinner = () => <span className="spinner" aria-label="Chargement" />;

export function Loading({ rows = 0 }: { rows?: number }) {
  if (!rows) return <div className="loading-block"><Spinner /></div>;
  return (
    <div className="stack-sm" style={{ padding: 18 }}>
      {Array.from({ length: rows }).map((_, i) => <div key={i} className="skeleton" style={{ height: 38 }} />)}
    </div>
  );
}

export function EmptyState({ icon, title, text, action }: { icon?: ReactNode; title: string; text?: string; action?: ReactNode }) {
  return (
    <div className="empty">
      <div className="empty-icon">{icon ?? <Inbox size={24} />}</div>
      <h3>{title}</h3>
      {text && <p>{text}</p>}
      {action && <div style={{ marginTop: 16 }}>{action}</div>}
    </div>
  );
}

export function ErrorBox({ error, onRetry }: { error: ApiError | Error | null; onRetry?: () => void }) {
  if (!error) return null;
  return (
    <div className="alert-box error">
      <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: 1 }} />
      <div className="grow">{error.message}</div>
      {onRetry && <Button size="sm" variant="ghost" onClick={onRetry}>Réessayer</Button>}
    </div>
  );
}

// ------------------------------------------------------------------ Pagination
export function Pagination({ page, pages, total, onChange }: { page: number; pages: number; total: number; onChange: (p: number) => void }) {
  return (
    <div className="pagination">
      <span>{total} élément{total > 1 ? "s" : ""} · page {page} / {pages}</span>
      <div className="row" style={{ gap: 6 }}>
        <Button size="sm" iconOnly variant="ghost" disabled={page <= 1} onClick={() => onChange(page - 1)}
          aria-label="Page précédente" icon={<ChevronLeft size={16} />} />
        <Button size="sm" iconOnly variant="ghost" disabled={page >= pages} onClick={() => onChange(page + 1)}
          aria-label="Page suivante" icon={<ChevronRight size={16} />} />
      </div>
    </div>
  );
}

// ------------------------------------------------------------------ En-tête de page
export function PageHeader({ eyebrow, title, accent, description, actions }: {
  eyebrow?: string; title: string; accent?: string; description?: string; actions?: ReactNode;
}) {
  return (
    <header className="page-header fade-up">
      <div>
        {eyebrow && <div className="eyebrow">{eyebrow}</div>}
        <h1 className="page-title">{title} {accent && <span className="accent">{accent}</span>}</h1>
        {description && <p className="page-desc">{description}</p>}
      </div>
      {actions && <div className="row wrap">{actions}</div>}
    </header>
  );
}

// ------------------------------------------------------------------ Onglets
export function Tabs<T extends string>({ value, onChange, items }: {
  value: T; onChange: (v: T) => void; items: { value: T; label: string; icon?: ReactNode; hidden?: boolean }[];
}) {
  return (
    <div className="tabs" role="tablist">
      {items.filter((i) => !i.hidden).map((i) => (
        <button key={i.value} role="tab" aria-selected={value === i.value}
          className={`tab ${value === i.value ? "active" : ""}`} onClick={() => onChange(i.value)}>
          {i.icon}{i.label}
        </button>
      ))}
    </div>
  );
}

// ------------------------------------------------------------------ Statistique
export function StatCard({ icon, label, value, unit, foot, tone = "teal", delay = 0 }: {
  icon: ReactNode; label: string; value: ReactNode; unit?: string; foot?: ReactNode;
  tone?: "teal" | "success" | "warning" | "danger" | "info" | "violet"; delay?: number;
}) {
  const vars = {
    "--stat-bg": `var(--${tone === "teal" ? "teal" : tone}-soft)`,
    "--stat-fg": `var(--${tone === "teal" ? "teal-400" : tone})`,
    "--stat-glow": `var(--${tone === "teal" ? "teal" : tone}-soft)`,
    animationDelay: `${delay}ms`,
  } as CSSProperties;
  return (
    <div className="card stat fade-up" style={vars}>
      <div className="stat-top"><div className="stat-icon">{icon}</div></div>
      <div className="stat-value">{value}{unit && <small>{unit}</small>}</div>
      <div className="stat-label">{label}</div>
      {foot && <div className="stat-foot">{foot}</div>}
    </div>
  );
}

export function Avatar({ name, size }: { name?: string | null; size?: "sm" | "lg" }) {
  return <span className={`avatar ${size ? `avatar-${size}` : ""}`} title={name ?? ""}>{initials(name)}</span>;
}

export function Progress({ value }: { value: number }) {
  return <div className="progress" aria-valuenow={value} role="progressbar"><span style={{ width: `${Math.min(100, Math.max(0, value))}%` }} /></div>;
}
