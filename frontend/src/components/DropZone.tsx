import { type ReactNode, useEffect, useRef, useState } from "react";

/** Makes the whole window accept files. Dragging text or links is ignored. */
export function DropZone({ onFiles, label, children }: { onFiles: (files: File[]) => void; label: string; children: ReactNode }) {
  const [over, setOver] = useState(false);
  const latest = useRef(onFiles);
  latest.current = onFiles;
  useEffect(() => {
    let depth = 0;
    const hasFiles = (e: DragEvent) => !!e.dataTransfer?.types.includes("Files");
    const enter = (e: DragEvent) => hasFiles(e) && (e.preventDefault(), depth++, setOver(true));
    const leave = (e: DragEvent) => hasFiles(e) && --depth <= 0 && ((depth = 0), setOver(false));
    const move = (e: DragEvent) => hasFiles(e) && e.preventDefault();
    const drop = (e: DragEvent) => {
      if (!hasFiles(e)) return;
      e.preventDefault();
      depth = 0;
      setOver(false);
      const files = [...(e.dataTransfer?.files ?? [])];
      if (files.length) latest.current(files);
    };
    const events = { dragenter: enter, dragleave: leave, dragover: move, drop } as const;
    for (const [name, handler] of Object.entries(events)) window.addEventListener(name as "drop", handler as (e: DragEvent) => void);
    return () => {
      for (const [name, handler] of Object.entries(events)) window.removeEventListener(name as "drop", handler as (e: DragEvent) => void);
    };
  }, []);
  return (
    <>
      {children}
      {over && (
        <div aria-hidden className="pointer-events-none fixed inset-3 z-40 grid place-items-center rounded-control border-2 border-dashed border-pen bg-pen-wash/90">
          <p className="text-title font-semibold text-pen">{label}</p>
        </div>
      )}
    </>
  );
}
