import { Plus } from "lucide-react";
import { useState } from "react";
import { Link, useLocation } from "wouter";
import { DropZone } from "../components/DropZone";
import { SearchField } from "../components/SearchField";
import { Button, ButtonLink, Notice, Progress, Skeleton, StateMark } from "../components/ui";
import { type Assignment, api } from "../lib/api";
import { type Group, groups, home, isBusy, search } from "../lib/assignments";
import { dropped } from "../lib/dropped";
import { imagesLeft, plural, when } from "../lib/format";
import { useData, useTitle } from "../lib/hooks";

const SHOWN = 8;

export function Assignments() {
  useTitle("Assignments");
  const [, go] = useLocation();
  const { data, error, refresh } = useData(api.assignments, "assignments", (all) => (all.some(isBusy) ? 1500 : 20000));
  const [query, setQuery] = useState("");
  const list = data ? groups(search(data, query)) : [];
  return (
    <DropZone
      label="Drop to add an assignment"
      onFiles={(files) => {
        dropped.put(files);
        go("/new");
      }}
    >
      <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
        <h1 className="text-title">Assignments</h1>
        {(!data || data.length > 0) && (
          <ButtonLink href="/new" look="primary">
            <Plus size={18} aria-hidden />
            Add an assignment
          </ButtonLink>
        )}
      </div>
      {error && (
        <div className="mt-6">
          <Notice tone="error" title={error.message} action={<Button onClick={refresh}>Try again</Button>} />
        </div>
      )}
      {!data && !error && (
        <div className="mt-8">
          <Skeleton lines={5} />
        </div>
      )}
      {data && !data.length && <Empty />}
      {data && data.length > 0 && (
        <div className="mt-5">
          <SearchField value={query} onChange={setQuery} />
        </div>
      )}
      {data && data.length > 0 && !list.length && <p className="mt-8 text-lead">Nothing matches "{query.trim()}". Try part of the title or the student label.</p>}
      <div className="mt-8 space-y-10">
        {list.map((group) => (
          <Section key={group.id} group={group} />
        ))}
      </div>
    </DropZone>
  );
}

const HELP: Record<Group["id"], string> = {
  check: "Compare the highlighted words with the page. The results depend on it.",
  problem: "Open one to see why, and to try again.",
  working: "You can close this window. Reading continues while InkDetect runs.",
  ready: "The newest come first.",
};

function Section({ group }: { group: Group }) {
  const items = group.id === "ready" ? group.items.slice(0, SHOWN) : group.items;
  return (
    <section aria-labelledby={`group-${group.id}`} className="grid gap-x-8 gap-y-3 lg:grid-cols-[15rem_minmax(0,1fr)]">
      <div className="lg:pt-3">
        <h2 id={`group-${group.id}`} className="text-head">
          {group.title} <span className="font-normal text-graphite tabular-nums">{group.items.length}</span>
        </h2>
        <p className="mt-1 max-w-[40ch] text-note text-graphite">{HELP[group.id]}</p>
      </div>
      <div>
        <ul className="sheet divide-y divide-rule">
          {items.map((a) => (
            <Row key={a.id} a={a} />
          ))}
        </ul>
        {items.length < group.items.length && (
          <p className="mt-3">
            <Link href="/history" className="link">
              See all {group.items.length} in History
            </Link>
          </p>
        )}
      </div>
    </section>
  );
}

function Row({ a }: { a: Assignment }) {
  return (
    <li className="relative px-4 py-3.5 transition-colors hover:bg-pen-wash/60 sm:px-5">
      <div className="grid gap-x-6 gap-y-1 sm:grid-cols-[minmax(0,5fr)_minmax(0,6fr)] sm:items-center">
        <div className="min-w-0">
          <Link href={home(a)} className="font-semibold text-ink after:absolute after:inset-0 hover:text-pen">
            {a.title}
          </Link>
          <p className="text-note break-words text-graphite">{[a.student, plural(a.pages, "page"), when(a.created_at), imagesLeft(a).toLowerCase()].filter(Boolean).join(", ")}</p>
        </div>
        <Outcome a={a} />
      </div>
    </li>
  );
}

function Outcome({ a }: { a: Assignment }) {
  if (a.status === "failed") return <p className="text-note">{a.job?.error ?? "None of the pages could be read."}</p>;
  if (isBusy(a)) {
    const waiting = a.job?.status === "queued";
    const stage = waiting ? (a.job!.ahead ? `Waiting for ${plural(a.job!.ahead, "other assignment")}` : "Starting") : a.job?.stage || "Starting";
    return (
      <div>
        <p className="text-note tabular-nums">{stage}</p>
        {!waiting && (
          <div className="mt-1.5 max-w-80">
            <Progress value={a.job?.progress ?? null} label={`${a.title}: ${stage}`} />
          </div>
        )}
      </div>
    );
  }
  if (a.status === "review") return <p className="text-note">{a.failed_pages ? `${plural(a.failed_pages, "page")} could not be read` : "Read and ready to check"}</p>;
  if (!a.report) return null;
  return (
    <div className="flex flex-wrap items-center gap-x-6 gap-y-1 text-note">
      <span className="flex min-w-48 items-center gap-2">
        <StateMark state={a.report.state} size={17} />
        <span>
          <span className="sr-only">AI-writing indicators: </span>
          {a.report.label}
        </span>
      </span>
      <span className={a.report.matches ? "" : "text-graphite"}>{a.report.matches ? plural(a.report.matches, "similar passage") : "No similar passages"}</span>
      {a.report.stale && <span className="text-amber">Out of date</span>}
    </div>
  );
}

function Empty() {
  return (
    <div className="sheet mt-8 grid gap-10 px-6 py-10 sm:px-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] lg:items-center lg:py-14">
      <div>
        <h2 className="text-title">No assignments yet</h2>
        <p className="mt-3 max-w-[52ch] text-lead">Drop photos, scans or a PDF of a student's work anywhere on this page. InkDetect reads it, you check the text, and then you get a report.</p>
        <div className="mt-6">
          <ButtonLink href="/new" look="primary">
            <Plus size={18} aria-hidden />
            Add an assignment
          </ButtonLink>
        </div>
        <p className="mt-6 max-w-[52ch] text-note text-graphite">Nothing leaves this Mac. Original images are deleted after 7 days unless you choose otherwise in Settings.</p>
      </div>
      <Sample />
    </div>
  );
}

/** A small, labelled example of what checking looks like. */
function Sample() {
  return (
    <figure className="rounded-sheet border border-rule bg-desk/50 p-5 sm:p-7">
      <p className="max-w-[44ch] text-read">
        Our town should keep the library open on Sundays. Many <span className="mark-check">familys</span> work on weekdays. <span className="mark-exact">Public libraries give everyone free access to information.</span>
      </p>
      <figcaption className="mt-5 space-y-1.5 border-t border-rule pt-4 text-note text-graphite">
        <p>
          <span className="mark-check px-0.5 text-ink">Highlighted</span> words were hard to read. Compare them with the page.
        </p>
        <p>
          <span className="mark-exact text-ink">Underlined</span> passages also appear in another document.
        </p>
      </figcaption>
    </figure>
  );
}
