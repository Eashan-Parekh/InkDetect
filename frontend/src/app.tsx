import { type ReactNode, useEffect, useRef } from "react";
import { Link, Route, Switch, useLocation, useRoute } from "wouter";
import { api } from "./lib/api";
import { useData } from "./lib/hooks";
import { Assignments } from "./screens/Assignments";
import { History } from "./screens/History";
import { NewAssignment } from "./screens/NewAssignment";
import { NotFound } from "./screens/NotFound";
import { Reading } from "./screens/Reading";
import { References } from "./screens/References";
import { ReportScreen } from "./screens/Report";
import { SettingsScreen } from "./screens/Settings";
import { TextCheck } from "./screens/TextCheck";

export function App() {
  return (
    <Shell>
      <Switch>
        <Route path="/" component={Assignments} />
        <Route path="/new" component={NewAssignment} />
        <Route path="/history" component={History} />
        <Route path="/references" component={References} />
        <Route path="/settings" component={SettingsScreen} />
        <Route path="/a/:id">{(p) => <Reading key={p.id} id={p.id} />}</Route>
        <Route path="/a/:id/text">{(p) => <TextCheck key={p.id} id={p.id} />}</Route>
        <Route path="/a/:id/:part">{(p) => (["report", "ai", "similarity", "writing"].includes(p.part) ? <ReportScreen key={p.id} id={p.id} part={p.part as "report"} /> : <NotFound />)}</Route>
        <Route>{() => <NotFound />}</Route>
      </Switch>
    </Shell>
  );
}

const MENU = [
  { href: "/", label: "Assignments" },
  { href: "/history", label: "History" },
  { href: "/references", label: "References" },
  { href: "/settings", label: "Settings" },
];

function Shell({ children }: { children: ReactNode }) {
  const [path] = useLocation();
  const main = useRef<HTMLElement>(null);
  const first = useRef(true);

  // A new screen starts at the top, and screen readers hear where they are.
  const screen = path.replace(/\/(report|ai|similarity|writing)$/, "/report");
  useEffect(() => {
    if (first.current) {
      first.current = false;
      return;
    }
    window.scrollTo(0, 0);
    main.current?.focus({ preventScroll: true });
  }, [screen]);

  return (
    <div className="flex min-h-dvh flex-col">
      <a href="#content" onClick={(e) => (e.preventDefault(), main.current?.focus())} className="sr-only z-50 rounded-control bg-sheet px-4 py-3 font-semibold text-pen focus:not-sr-only focus:fixed focus:top-2 focus:left-2">
        Skip to content
      </a>
      <header className="shell bg-ink text-white">
        <div className="mx-auto flex max-w-[86rem] flex-wrap items-center gap-x-8 px-4 sm:px-6 lg:px-8">
          <Link href="/" className="flex items-center gap-2.5 py-3 text-lead font-semibold tracking-tight" aria-label="InkDetect, start page">
            <Wordmark />
          </Link>
          <nav aria-label="Main" className="-mx-2 flex min-w-0 flex-1 overflow-x-auto max-sm:order-last max-sm:basis-full" data-scrolls>
            {MENU.map((item) => (
              <MenuLink key={item.href} {...item} path={path} />
            ))}
          </nav>
        </div>
      </header>
      <WorkerNotice />
      <main id="content" ref={main} tabIndex={-1} className="mx-auto w-full max-w-[86rem] flex-1 px-4 pt-7 pb-16 sm:px-6 lg:px-8 lg:pt-9">
        {children}
      </main>
    </div>
  );
}

function MenuLink({ href, label, path }: { href: string; label: string; path: string }) {
  const current = href === "/" ? path === "/" || path === "/new" : path.startsWith(href);
  return (
    <Link href={href} aria-current={current ? "page" : undefined} className={`relative px-3 py-3.5 whitespace-nowrap transition-colors max-sm:px-2 ${current ? "text-white" : "text-white/75 hover:text-white"}`}>
      {label}
      {current && <span aria-hidden className="absolute inset-x-3 bottom-2 h-[3px] rounded-full bg-highlighter max-sm:inset-x-2" />}
    </Link>
  );
}

function Wordmark() {
  return (
    <>
      <svg width="26" height="26" viewBox="0 0 26 26" aria-hidden>
        <rect x="4" y="2" width="18" height="22" rx="1.5" className="fill-sheet" />
        <rect x="7.5" y="10.200" width="8" height="4.600" rx="1" className="fill-highlighter" />
        <path d="M7.500 7h11M7.500 12.500h7M7.500 18c1.300-1.600 2.500-1.600 3.500 0s2.200 1.600 3.500 0 2.500-1.600 4 0" className="stroke-ink" strokeWidth="1.700" strokeLinecap="round" fill="none" />
      </svg>
      InkDetect
    </>
  );
}

/** Uploads wait safely in a queue if the reader has stopped, but say so. */
function WorkerNotice() {
  const [onSettings] = useRoute("/settings");
  const { data } = useData(api.health, "health", () => 15000);
  if (!data || data.worker || onSettings || !data.working) return null;
  return (
    <p role="status" className="border-b border-amber/30 bg-amber-wash px-4 py-2 text-center text-note text-ink">
      The page reader is restarting. Work that is waiting will continue by itself.
    </p>
  );
}
