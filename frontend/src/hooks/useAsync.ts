import { useCallback, useEffect, useRef, useState, type DependencyList } from "react";
import { ApiError } from "@/api/http";

/** Chargement de données avec état (loading / error / data) et rechargement. */
export function useAsync<T>(fn: () => Promise<T>, deps: DependencyList = [], options: { pollMs?: number } = {}) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(true);
  const seq = useRef(0);

  const run = useCallback(async (silent = false) => {
    const id = ++seq.current;
    if (!silent) setLoading(true);
    try {
      const res = await fn();
      if (id === seq.current) {
        setData(res);
        setError(null);
      }
    } catch (e) {
      if (id === seq.current) setError(e instanceof ApiError ? e : new ApiError(0, "UNKNOWN", String(e)));
    } finally {
      if (id === seq.current) setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  useEffect(() => {
    run();
  }, [run]);

  useEffect(() => {
    if (!options.pollMs) return;
    const t = setInterval(() => run(true), options.pollMs);
    return () => clearInterval(t);
  }, [run, options.pollMs]);

  return { data, error, loading, reload: () => run(true), setData };
}

export function useDebounce<T>(value: T, ms = 300): T {
  const [v, setV] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setV(value), ms);
    return () => clearTimeout(t);
  }, [value, ms]);
  return v;
}
