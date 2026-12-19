import { Search } from "lucide-react";
import { useState } from "react";
import { Link } from "wouter";
import { Button, ButtonLink, Notice, Skeleton, StateMark } from "../components/ui";
import { type Assignment, api } from "../lib/api";
import { home, isBusy, search } from "../lib/assignments";
import { plural, until, when } from "../lib/format";
import { useData, useTitle } from "../lib/hooks";

const STEP = 50;
const STATUS: Record<Assignment["status"], string> = { reading: "Being read", review: "Text to check", analysing: "Being analyzed", ready: "Report ready", failed: "Could not be read" };

export function History() {
  useTitle("History");
  const { data, error, refresh } = useData(api.assignments, "history", (all) => (all.some(isBusy) ? 3000 : 30000));
  const [query, setQuery] = useState("");
  const [shown, setShown] = useState(STEP);
  const found = data ? search(data, query) : [];
  return (
    <>
      <h1 className="text-title">History</h1>
      <p className="mt-1 max-w-[65ch] text-graphite">Everything stored on this Mac. Text and reports stay until you delete them.</p>
      {error && (
        <div className="mt-6">
          <Notice tone="error" title={error.message} action={<Button onClick={refresh}>Try again</Button>} />
        </div>
      )}
      {!data && !error && (
        <div className="mt-8">
          <Skeleton lines={6} />
        </div>
      )}
      {data && !data.length && (
        <div className="mt-8 max-w-[60ch]">
          <p className="text-lead">Nothing here yet. Assignments appear once you add them.</p>
          <div className="mt-5">
            <ButtonLink href="/new" look="primary">
              Add an assignment
            </ButtonLink>
          </div>
        </div>
      )}
      {data && data.length > 0 && (
        <>
          <div className="relative mt-6 max-w-md">
            <Search size={18} aria-hidden className="absolute top-1/2 left-3 -translate-y-1/2 text-graphite" />
            <input
              type="search"
              aria-label="Search by title or student label"
              placeholder="Title or student label"
              value={query}
              onChange={(e) => (setQuery(e.target.value), setShown(STEP))}
              className="h-11 w-full rounded-control border border-edge bg-sheet pr-3 pl-10 placeholder:text-graphite hover:border-ink focus-visible:outline-offset-0"
            />
          </div>
          <p role="status" className="mt-3 text-graphite tabular-nums">
            {query.trim() ? `${found.length} of ${plural(data.length, "assignment")}` : plural(data.length, "assignment")}
          </p>
          {found.length ? (
            <table className="sheet mt-3 w-full text-left max-md:block">
              <thead className="text-note text-graphite max-md:sr-only">
                <tr className="border-b border-rule">
                  <th className="px-5 py-2.5 font-normal">Assignment</th>
                  <th className="px-3 py-2.5 font-normal">Added</th>
                  <th className="px-3 py-2.5 font-normal">AI-writing indicators</th>
                  <th className="px-3 py-2.5 font-normal">Similar passages</th>
                  <th className="px-5 py-2.5 font-normal">Original images</th>
                </tr>
              </thead>
              <tbody className="max-md:block">
                {found.slice(0, shown).map((a) => (
                  <Row key={a.id} a={a} />
                ))}
              </tbody>
            </table>
          ) : (
            <p className="mt-6 text-lead">Nothing matches "{query.trim()}". Try part of the title or the student label.</p>
          )}
          {found.length > shown && (
            <div className="mt-4">
              <Button onClick={() => setShown(shown + STEP)}>Show {Math.min(STEP, found.length - shown)} more</Button>
            </div>
          )}
        </>
      )}
    </>
  );
}

function Row({ a }: { a: Assignment }) {
  const cell = "align-top max-md:block max-md:px-4 max-md:py-0.5 md:px-3 md:py-3";
  const label = "text-graphite md:hidden";
  return (
    <tr className="relative border-rule transition-colors not-first:border-t hover:bg-pen-wash/60 max-md:block max-md:py-3">
      <td className={`${cell} md:pl-5`}>
        <Link href={home(a)} className="font-semibold after:absolute after:inset-0 hover:text-pen">
          {a.title}
        </Link>
        <span className="block text-note text-graphite">{[a.student, plural(a.pages, "page")].filter(Boolean).join(", ")}</span>
      </td>
      <td className={`${cell} whitespace-nowrap`}>
        <span className={label}>Added: </span>
        {when(a.created_at)}
      </td>
      <td className={cell}>
        {a.report ? (
          <span className="inline-flex items-center gap-2">
            <StateMark state={a.report.state} size={17} />
            {a.report.label}
          </span>
        ) : (
          <span className="text-graphite">{STATUS[a.status]}</span>
        )}
      </td>
      <td className={`${cell} tabular-nums ${a.report ? "" : "max-md:hidden"}`}>
        <span className={label}>Similar passages: </span>
        {a.report ? a.report.matches || "None" : <span className="text-graphite">Not compared</span>}
      </td>
      <td className={`${cell} text-graphite md:pr-5`}>
        <span className={label}>Original images: </span>
        {a.originals_deleted_at ? "Deleted" : a.originals_due_at ? `Deleted ${until(a.originals_due_at)}` : "Kept"}
      </td>
    </tr>
  );
}
