/**
 * Couche HTTP centralisée : jeton JWT, format d'erreur uniforme, délai d'attente.
 * Toutes les requêtes passent par la passerelle /api/<service>/...
 */

const TOKEN_KEY = "ct360.token";
const TIMEOUT_MS = 15000;

export type ServiceName =
  | "auth" | "admin" | "employee" | "project" | "monitoring" | "incident" | "notification" | "reporting";

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public details?: unknown,
  ) {
    super(message);
  }

  /** Erreurs de validation par champ, prêtes pour react-hook-form. */
  get fieldErrors(): Record<string, string> {
    if (!Array.isArray(this.details)) return {};
    return Object.fromEntries(
      (this.details as { field?: string; message?: string }[])
        .filter((d) => d.field)
        .map((d) => [d.field as string, d.message ?? "Valeur invalide"]),
    );
  }
}

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (t: string) => localStorage.setItem(TOKEN_KEY, t),
  clear: () => localStorage.removeItem(TOKEN_KEY),
};

let onUnauthorized: (() => void) | null = null;
export const setUnauthorizedHandler = (fn: () => void) => {
  onUnauthorized = fn;
};

type Query = Record<string, string | number | boolean | null | undefined>;

function buildUrl(service: ServiceName, path: string, query?: Query) {
  const url = new URL(`/api/${service}${path}`, window.location.origin);
  Object.entries(query ?? {}).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "") url.searchParams.set(k, String(v));
  });
  return url.toString();
}

async function request<T>(
  method: string,
  service: ServiceName,
  path: string,
  options: { body?: unknown; query?: Query } = {},
): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
  const headers: Record<string, string> = { Accept: "application/json" };
  const token = tokenStore.get();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (options.body !== undefined) headers["Content-Type"] = "application/json";

  let res: Response;
  try {
    res = await fetch(buildUrl(service, path, options.query), {
      method,
      headers,
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
      signal: controller.signal,
    });
  } catch (e) {
    const aborted = e instanceof DOMException && e.name === "AbortError";
    throw new ApiError(0, aborted ? "TIMEOUT" : "NETWORK_ERROR",
      aborted ? "Le serveur met trop de temps à répondre" : "Impossible de joindre le serveur");
  } finally {
    clearTimeout(timer);
  }

  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const err = data?.error ?? {};
    if (res.status === 401 && path !== "/login") onUnauthorized?.();
    throw new ApiError(res.status, err.code ?? "HTTP_ERROR",
      err.message ?? (res.status >= 500 ? "Service temporairement indisponible" : `Erreur ${res.status}`),
      err.details);
  }
  return data as T;
}

export const http = {
  get: <T>(s: ServiceName, p: string, query?: Query) => request<T>("GET", s, p, { query }),
  post: <T>(s: ServiceName, p: string, body?: unknown, query?: Query) => request<T>("POST", s, p, { body, query }),
  put: <T>(s: ServiceName, p: string, body?: unknown) => request<T>("PUT", s, p, { body }),
  patch: <T>(s: ServiceName, p: string, body?: unknown) => request<T>("PATCH", s, p, { body }),
  del: <T = void>(s: ServiceName, p: string) => request<T>("DELETE", s, p),
};
