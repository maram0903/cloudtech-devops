import { createContext, useCallback, useContext, useState, type ReactNode } from "react";
import { CheckCircle2, Info, XCircle } from "lucide-react";
import { ApiError } from "@/api/http";

type Kind = "success" | "error" | "info";
interface ToastItem { id: number; kind: Kind; message: string; }
interface ToastApi {
  success: (m: string) => void;
  error: (e: unknown) => void;
  info: (m: string) => void;
}

const ToastContext = createContext<ToastApi | null>(null);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);
  const push = useCallback((kind: Kind, message: string) => {
    const id = Date.now() + Math.random();
    setItems((xs) => [...xs, { id, kind, message }]);
    setTimeout(() => setItems((xs) => xs.filter((x) => x.id !== id)), 4200);
  }, []);
  const api: ToastApi = {
    success: (m) => push("success", m),
    info: (m) => push("info", m),
    error: (e) => push("error", e instanceof ApiError || e instanceof Error ? e.message : String(e)),
  };
  const Icon = { success: CheckCircle2, error: XCircle, info: Info };
  return (
    <ToastContext.Provider value={api}>
      {children}
      <div className="toasts" role="status" aria-live="polite">
        {items.map((t) => {
          const I = Icon[t.kind];
          return <div key={t.id} className={`toast ${t.kind}`}><I size={18} /><span>{t.message}</span></div>;
        })}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast(): ToastApi {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error("useToast doit être utilisé dans <ToastProvider>");
  return ctx;
}
