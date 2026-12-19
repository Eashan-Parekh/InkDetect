import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ApiError, type AssignmentDetail, api } from "./api";
import type { Draft } from "./stops";

export type Saving = "saved" | "saving" | "failed";

/**
 * The teacher's edits. Changes show at once and are saved one at a time in the
 * background. A failed save keeps everything on screen until it works.
 */
export function useTranscript(a: AssignmentDetail) {
  const [drafts, setDrafts] = useState<Draft[]>(() => a.page_list.map((p) => ({ text: p.text, checked: new Set(p.checked) })));
  const [saving, setSaving] = useState<Saving>("saved");
  const [error, setError] = useState<ApiError | null>(null);
  const now = useRef({ drafts, version: a.transcript_version, text: new Set<number>(), checked: new Set<number>() });
  const running = useRef<Promise<boolean> | null>(null);

  const save = useCallback(async (): Promise<boolean> => {
    const s = now.current;
    setSaving("saving");
    while (s.text.size || s.checked.size) {
      const isText = s.text.size > 0;
      const set = isText ? s.text : s.checked;
      const index = set.values().next().value as number;
      const draft = s.drafts[index]!;
      const page = a.page_list[index]!.id;
      set.delete(index); // a newer change puts it back while this one is being sent
      try {
        if (isText) s.version = (await api.saveText(a.id, page, draft.text, s.version)).version;
        else await api.saveChecked(a.id, page, [...draft.checked]);
      } catch (e) {
        set.add(index);
        setError(e instanceof ApiError ? e : new ApiError("Something went wrong. Try again.", 0));
        setSaving("failed");
        return false;
      }
    }
    setError(null);
    setSaving("saved");
    return true;
  }, [a]);

  /** Resolves to true once everything is saved. */
  const flush = useCallback(async (): Promise<boolean> => {
    while (running.current) await running.current;
    if (!now.current.text.size && !now.current.checked.size) return true;
    running.current = save();
    const done = await running.current;
    running.current = null;
    return done;
  }, [save]);

  const change = useCallback(
    (index: number, next: Partial<Draft>) => {
      const s = now.current;
      const old = s.drafts[index]!;
      if (next.text !== undefined && next.text !== old.text) s.text.add(index);
      if (next.checked) s.checked.add(index);
      s.drafts = s.drafts.map((d, i) => (i === index ? { ...d, ...next } : d));
      setDrafts(s.drafts);
      void flush();
    },
    [flush],
  );

  useEffect(() => {
    const warn = (e: BeforeUnloadEvent) => (now.current.text.size || now.current.checked.size || running.current) && e.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, []);

  return useMemo(() => ({ drafts, saving, error, change, flush, version: () => now.current.version }), [drafts, saving, error, change, flush]);
}
