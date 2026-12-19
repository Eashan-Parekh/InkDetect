import { CircleAlert, CircleCheck, CircleDashed } from "lucide-react";
import { useEffect } from "react";
import { useLocation } from "wouter";
import { DeleteAssignment, useAction } from "../components/AssignmentTools";
import { Button, Notice, Progress, Skeleton } from "../components/ui";
import { type AssignmentDetail, api, type Page } from "../lib/api";
import { home, isBusy } from "../lib/assignments";
import { plural } from "../lib/format";
import { useData, useTitle } from "../lib/hooks";
import { NotFound } from "./NotFound";

/** Progress while pages are read or a report is made, and what went wrong if it failed. */
export function Reading({ id }: { id: string }) {
  const { data: a, error, refresh } = useData(() => api.assignment(id), id, (x) => (isBusy(x) ? 900 : null));
  const [, go] = useLocation();
  useTitle(a?.title ?? "");
  const done = a && a.status !== "failed" && !isBusy(a);
  useEffect(() => {
    if (done) go(home(a), { replace: true });
  }, [done, a, go]);

  if (error?.status === 404) return <NotFound what="This assignment is not here." />;
  if (!a) return error ? <Notice tone="error" title={error.message} action={<Button onClick={refresh}>Try again</Button>} /> : <Skeleton lines={6} />;
  return (
    <div className="max-w-3xl">
      <h1 className="text-title">{a.title}</h1>
      {a.student && <p className="mt-1 text-graphite">{a.student}</p>}
      {a.status === "failed" ? <Failed a={a} refresh={refresh} /> : <Busy a={a} refresh={refresh} />}
    </div>
  );
}

function Busy({ a, refresh }: { a: AssignmentDetail; refresh: () => void }) {
  const stop = useAction();
  const job = a.job;
  const reading = a.status === "reading";
  const waiting = job?.status === "queued";
  const stage = waiting ? (job.ahead ? `Waiting for ${plural(job.ahead, "other assignment")}` : "Starting") : job?.stage || (reading ? "Starting" : "Finishing");
  const left = a.page_list.filter((p) => p.method === "pending").length;
  return (
    <>
      <div className="sheet mt-7 px-5 py-6 sm:px-7">
        <p role="status" className="text-lead font-semibold tabular-nums">
          {stage}
        </p>
        <div className="mt-3">
          <Progress value={waiting ? null : (job?.progress ?? null)} label={stage} />
        </div>
        <p className="mt-3 text-graphite">
          {reading ? `Each page is read twice, by two different readers. ${left > 1 ? `About ${about(left * 7)} for ${plural(left, "page")}.` : "This takes a few seconds."}` : "Comparing, measuring and checking the confirmed text. This takes a few seconds."}
        </p>
        {reading && a.page_list.length > 1 && (
          <ol className="mt-5 grid gap-x-6 gap-y-1.5 border-t border-rule pt-4 sm:grid-cols-2">
            {a.page_list.map((p) => (
              <PageState key={p.id} page={p} current={!waiting && p.method === "pending" && a.page_list.find((x) => x.method === "pending") === p} />
            ))}
          </ol>
        )}
      </div>
      <div className="mt-5 flex flex-wrap items-center gap-x-4 gap-y-3">
        <Button busy={stop.busy && "Stopping"} onClick={async () => (await stop.run(() => api.cancel(a.id))) && refresh()}>
          {reading ? "Stop reading" : "Stop"}
        </Button>
        <p className="text-note text-graphite">You can close this window. Work continues while InkDetect runs.</p>
      </div>
      {stop.error && (
        <div className="mt-4">
          <Notice tone="error" title={stop.error} />
        </div>
      )}
    </>
  );
}

const about = (seconds: number) => (seconds < 60 ? `${Math.ceil(seconds / 10) * 10} seconds` : plural(Math.ceil(seconds / 60), "minute"));

function PageState({ page, current }: { page: Page; current: boolean }) {
  const [Icon, label, color] = page.method === "failed" ? ([CircleAlert, "could not be read", "text-brick"] as const) : page.method === "pending" ? ([CircleDashed, current ? "being read" : "waiting", current ? "text-pen" : "text-graphite"] as const) : ([CircleCheck, "read", "text-ink"] as const);
  return (
    <li className={`flex items-center gap-2 ${current ? "font-semibold" : ""}`}>
      <Icon size={18} aria-hidden className={color} />
      <span>
        Page {page.position + 1} <span className={current ? "" : "text-graphite"}>{label}</span>
      </span>
    </li>
  );
}

function Failed({ a, refresh }: { a: AssignmentDetail; refresh: () => void }) {
  const retry = useAction();
  const stopped = a.job?.status === "cancelled";
  const reasons = [...new Set(a.page_list.map((p) => p.error).filter(Boolean))];
  return (
    <>
      <div className="mt-7">
        <Notice tone={stopped ? "warning" : "error"} title={stopped ? "Reading was stopped" : (a.job?.error ?? "None of the pages could be read.")}>
          {!stopped && reasons.map((r) => <p key={r}>{r}</p>)}
        </Notice>
      </div>
      {!stopped && (
        <div className="mt-6 max-w-[62ch]">
          <h2 className="text-head">What usually helps</h2>
          <ul className="mt-2 list-disc space-y-1 pl-5">
            <li>Photograph the page straight on, so that it fills the frame.</li>
            <li>Use even light. Daylight without a shadow across the page works best.</li>
            <li>Check that the photo is sharp when you zoom in on it.</li>
          </ul>
        </div>
      )}
      <div className="mt-7 flex flex-wrap gap-3">
        {!a.originals_deleted_at && (
          <Button look="primary" busy={retry.busy && "Starting"} onClick={async () => (await retry.run(() => api.retry(a.id))) && refresh()}>
            {stopped ? "Read the pages" : "Try reading again"}
          </Button>
        )}
        <DeleteAssignment a={a} />
      </div>
      {retry.error && (
        <div className="mt-4">
          <Notice tone="error" title={retry.error} />
        </div>
      )}
    </>
  );
}
