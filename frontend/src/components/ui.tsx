import { TriangleAlert, X } from "lucide-react";
import { type ButtonHTMLAttributes, type ReactNode, type Ref, useEffect, useId, useRef } from "react";
import { Link } from "wouter";
import type { AIState } from "../lib/api";

type Look = "primary" | "plain" | "quiet" | "danger";

const LOOK: Record<Look, string> = {
  primary: "bg-pen text-white hover:bg-pen-deep active:bg-ink disabled:bg-edge",
  plain: "bg-sheet text-ink border border-edge hover:border-ink hover:bg-desk/40 active:bg-desk disabled:text-graphite disabled:border-rule",
  quiet: "text-pen hover:bg-pen/10 active:bg-pen/15 disabled:text-graphite",
  danger: "bg-brick text-white hover:bg-brick-deep active:bg-ink disabled:bg-edge",
};

export const buttonClass = (look: Look = "plain", small = false) =>
  `inline-flex items-center justify-center gap-2 rounded-control font-semibold whitespace-nowrap transition-colors duration-150 disabled:cursor-not-allowed ${small ? "min-h-10 px-3 text-note max-md:min-h-11" : "min-h-11 px-4 text-ui"} ${LOOK[look]}`;

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  look?: Look;
  small?: boolean;
  busy?: string | false;
}

/** `busy` replaces the label while work is in progress and blocks a second press. */
export function Button({ look = "plain", small, busy, children, className = "", disabled, onClick, ...rest }: ButtonProps & { ref?: Ref<HTMLButtonElement> }) {
  return (
    <button type="button" {...rest} disabled={disabled} aria-disabled={busy ? true : undefined} onClick={busy ? (e) => e.preventDefault() : onClick} className={`${buttonClass(look, small)} ${busy ? "cursor-progress opacity-80" : ""} ${className}`}>
      {busy || children}
    </button>
  );
}

export function ButtonLink({ href, look = "plain", small, children, className = "" }: { href: string; look?: Look; small?: boolean; children: ReactNode; className?: string }) {
  return (
    <Link href={href} className={`${buttonClass(look, small)} ${className}`}>
      {children}
    </Link>
  );
}

export function Field({ label, hint, error, children }: { label: string; hint?: ReactNode; error?: string | null; children: (props: { id: string; "aria-describedby"?: string; "aria-invalid"?: true; className: string }) => ReactNode }) {
  const id = useId();
  const described = [hint ? `${id}-hint` : "", error ? `${id}-error` : ""].filter(Boolean).join(" ");
  return (
    <div>
      <label htmlFor={id} className="font-semibold">
        {label}
      </label>
      {hint && (
        <p id={`${id}-hint`} className="max-w-[60ch] text-note text-graphite">
          {hint}
        </p>
      )}
      <div className="mt-1.5">
        {children({
          id,
          ...(described ? { "aria-describedby": described } : {}),
          ...(error ? { "aria-invalid": true as const } : {}),
          className: `block w-full rounded-control border bg-sheet px-3 py-2.5 text-ui text-ink placeholder:text-graphite transition-colors hover:border-ink focus-visible:outline-offset-0 ${error ? "border-brick" : "border-edge"}`,
        })}
      </div>
      {error && (
        <p id={`${id}-error`} className="mt-1.5 flex items-start gap-1.5 text-note text-brick">
          <TriangleAlert size={16} className="mt-0.5 shrink-0" aria-hidden />
          {error}
        </p>
      )}
    </div>
  );
}

const TONE = {
  error: "border-brick/50 bg-brick-wash text-brick",
  warning: "border-amber/50 bg-amber-wash text-amber",
};

export function Notice({ tone = "warning", title, children, action }: { tone?: keyof typeof TONE; title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div role={tone === "error" ? "alert" : "status"} className={`flex flex-wrap items-center gap-x-4 gap-y-3 rounded-control border px-4 py-3 ${TONE[tone]}`}>
      <TriangleAlert size={20} className="shrink-0 self-start" aria-hidden />
      <div className="min-w-0 flex-1 basis-60">
        <p className="font-semibold">{title}</p>
        {children && <div className="text-ink">{children}</div>}
      </div>
      {action}
    </div>
  );
}

/** Uses the native dialog, which traps focus, closes on Escape and returns focus afterwards. */
export function Dialog({ open, title, onClose, children, actions }: { open: boolean; title: string; onClose: () => void; children: ReactNode; actions: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  const id = useId();
  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);
  return (
    <dialog ref={ref} aria-labelledby={id} onClose={onClose} onClick={(e) => e.target === ref.current && onClose()} className="m-auto w-[min(30rem,calc(100vw-2rem))] rounded-control bg-sheet p-0 text-ink shadow-lift open:animate-[settle_180ms_var(--ease-out)]">
      {open && (
        <div className="p-6">
          <div className="flex items-start justify-between gap-4">
            <h2 id={id} className="text-head">
              {title}
            </h2>
            <button type="button" onClick={onClose} aria-label="Close" className="-mt-2 -mr-2 grid size-10 max-md:size-11 place-items-center rounded-control text-graphite hover:bg-desk hover:text-ink">
              <X size={20} aria-hidden />
            </button>
          </div>
          <div className="mt-2 space-y-3">{children}</div>
          <div className="mt-6 flex flex-wrap justify-end gap-3">{actions}</div>
        </div>
      )}
    </dialog>
  );
}

export const STATE_COLOR: Record<AIState, string> = {
  INSUFFICIENT_EVIDENCE: "text-graphite",
  NO_STRONG_INDICATORS: "text-ink",
  INCONCLUSIVE: "text-amber",
  INDICATORS_PRESENT: "text-plum",
};

/** Four unrelated shapes, so the states do not read as steps on a scale. */
export function StateMark({ state, size = 20 }: { state: AIState; size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden className={`shrink-0 ${STATE_COLOR[state]}`}>
      {state === "INSUFFICIENT_EVIDENCE" && <rect x="2.5" y="2.5" width="15" height="15" strokeDasharray="3 2.6" />}
      {state === "NO_STRONG_INDICATORS" && <circle cx="10" cy="10" r="7.5" />}
      {state === "INCONCLUSIVE" && (
        <>
          <circle cx="7.2" cy="10" r="5.4" />
          <circle cx="12.8" cy="10" r="5.4" />
        </>
      )}
      {state === "INDICATORS_PRESENT" && <path d="M10 1.5 18.500 10 10 18.500 1.500 10Z" fill="currentColor" stroke="none" />}
    </svg>
  );
}

export function Progress({ value, label }: { value: number | null; label: string }) {
  return (
    <div role="progressbar" aria-label={label} aria-valuemin={0} aria-valuemax={100} {...(value === null ? {} : { "aria-valuenow": Math.round(value * 100) })} className="h-1.5 overflow-hidden rounded-full bg-desk-deep">
      <div className={`h-full origin-left rounded-full bg-pen transition-transform duration-500 ease-out ${value === null ? "animate-pulse" : ""}`} style={{ transform: `scaleX(${value === null ? 0.3 : Math.max(0.02, value)})` }} />
    </div>
  );
}

export function Skeleton({ lines = 3 }: { lines?: number }) {
  return (
    <div role="status" aria-label="Loading" className="space-y-3 py-2">
      {Array.from({ length: lines }, (_, i) => (
        <div key={i} className="h-5 animate-pulse rounded-sheet bg-desk-deep" style={{ width: `${92 - ((i * 17) % 40)}%` }} />
      ))}
    </div>
  );
}
