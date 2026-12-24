const dateFmt = new Intl.DateTimeFormat("fr-FR", { day: "2-digit", month: "short", year: "numeric" });
const dateTimeFmt = new Intl.DateTimeFormat("fr-FR", {
  day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit",
});
const rtf = new Intl.RelativeTimeFormat("fr", { numeric: "auto" });

export const fmtDate = (v?: string | null) => (v ? dateFmt.format(new Date(v)) : "—");
export const fmtDateTime = (v?: string | null) => (v ? dateTimeFmt.format(new Date(v)) : "—");
export const fmtNumber = (v?: number | null, digits = 0) =>
  v === null || v === undefined ? "—" : v.toLocaleString("fr-FR", { maximumFractionDigits: digits });

export function timeAgo(v?: string | null): string {
  if (!v) return "—";
  const diff = (new Date(v).getTime() - Date.now()) / 1000;
  const abs = Math.abs(diff);
  if (abs < 60) return "à l'instant";
  if (abs < 3600) return rtf.format(Math.round(diff / 60), "minute");
  if (abs < 86400) return rtf.format(Math.round(diff / 3600), "hour");
  if (abs < 86400 * 30) return rtf.format(Math.round(diff / 86400), "day");
  return fmtDate(v);
}

export function fmtMinutes(min?: number | null): string {
  if (min === null || min === undefined) return "—";
  const m = Math.abs(min);
  if (m < 60) return `${m} min`;
  if (m < 60 * 48) return `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, "0")}`;
  return `${Math.round(m / 1440)} j`;
}

export const initials = (name?: string | null) =>
  (name ?? "?").split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0]?.toUpperCase()).join("");

export const toDateInput = (v?: string | null) => (v ? v.slice(0, 10) : "");

/** Convertit les chaînes vides d'un formulaire en null avant envoi à l'API. */
export function clean<T extends Record<string, unknown>>(obj: T): T {
  return Object.fromEntries(Object.entries(obj).map(([k, v]) => [k, v === "" ? null : v])) as T;
}
