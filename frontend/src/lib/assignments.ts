import type { Assignment } from "./api";

export interface Group {
  id: "check" | "working" | "problem" | "ready";
  title: string;
  items: Assignment[];
}

/** Grouped by what the teacher has to do, not by date. */
export function groups(all: readonly Assignment[]): Group[] {
  const pick = (id: Group["id"], title: string, test: (a: Assignment) => boolean) => ({ id, title, items: all.filter(test) });
  return [
    pick("check", "Text to check", (a) => a.status === "review"),
    pick("problem", "Could not be read", (a) => a.status === "failed"),
    pick("working", "Being read", (a) => a.status === "reading" || a.status === "analysing"),
    pick("ready", "Reports", (a) => a.status === "ready"),
  ].filter((g) => g.items.length) as Group[];
}

const plain = (s: string) => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();

/** Every word typed must appear in the title or the student label. */
export function search(all: readonly Assignment[], query: string): Assignment[] {
  const words = plain(query).split(/\s+/).filter(Boolean);
  return words.length ? all.filter((a) => words.every((w) => plain(`${a.title} ${a.student}`).includes(w))) : [...all];
}

export const isBusy = (a: Assignment) => a.status === "reading" || a.status === "analysing";

/** Where opening an assignment should lead. */
export const home = (a: Assignment) => `/a/${a.id}${a.status === "ready" ? "/report" : a.status === "review" ? "/text" : ""}`;
