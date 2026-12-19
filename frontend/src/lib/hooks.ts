import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError } from "./api";

export const message = (error: unknown) => (error instanceof ApiError ? error.message : "Something went wrong. Try again.");

/** Load data, keep the last good copy on failure, and refresh while `poll` says so. */
export function useData<T>(load: () => Promise<T>, key: string, poll?: (data: T) => number | null) {
  const [state, setState] = useState<{ key: string; data: T | null; error: ApiError | null }>({ key, data: null, error: null });
  const latest = useRef({ load, poll });
  latest.current = { load, poll };
  const run = useRef(0);

  const refresh = useCallback(async () => {
    const turn = ++run.current;
    try {
      const data = await latest.current.load();
      if (turn === run.current) setState({ key, data, error: null });
    } catch (error) {
      if (turn === run.current) setState((s) => ({ key, data: s.key === key ? s.data : null, error: error instanceof ApiError ? error : new ApiError("Something went wrong. Try again.", 0) }));
    }
  }, [key]);

  useEffect(() => {
    void refresh();
    return () => void run.current++;
  }, [refresh]);

  const current = state.key === key ? state : { data: null, error: null };
  const wait = current.error ? 4000 : current.data !== null ? (poll?.(current.data) ?? null) : null;
  useEffect(() => {
    if (wait === null) return;
    const timer = setInterval(() => document.visibilityState === "visible" && void refresh(), wait);
    return () => clearInterval(timer);
  }, [wait, refresh]);

  return { data: current.data, error: current.error, refresh };
}

export function useTitle(title: string) {
  useEffect(() => {
    document.title = title ? `${title} - InkDetect` : "InkDetect";
  }, [title]);
}
