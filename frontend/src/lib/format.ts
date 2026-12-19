const DAY = 86_400_000;

export const plural = (n: number, one: string, many = `${one}s`) => `${n.toLocaleString("en-US")} ${n === 1 ? one : many}`;

export function size(bytes: number): string {
  if (bytes < 1000) return `${bytes} bytes`;
  const units = ["KB", "MB", "GB"];
  let value = bytes / 1000;
  let i = 0;
  while (value >= 999.5 && i < 2) {
    value /= 1000;
    i++;
  }
  return `${value < 10 && i > 0 ? value.toFixed(1) : Math.round(value)} ${units[i]}`;
}

const midnight = (t: number) => new Date(t).setHours(0, 0, 0, 0);

export function when(seconds: number, now = Date.now()): string {
  const t = seconds * 1000;
  const days = Math.round((midnight(now) - midnight(t)) / DAY);
  const time = new Date(t).toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" });
  if (days === 0) return `Today at ${time}`;
  if (days === 1) return `Yesterday at ${time}`;
  return new Date(t).toLocaleDateString("en-US", { day: "numeric", month: "long", ...(new Date(t).getFullYear() === new Date(now).getFullYear() ? {} : { year: "numeric" }) });
}

/** "today", "tomorrow", "in 5 days" */
export function until(seconds: number, now = Date.now()): string {
  const days = Math.round((midnight(seconds * 1000) - midnight(now)) / DAY);
  if (days <= 0) return "today";
  return days === 1 ? "tomorrow" : `in ${days} days`;
}

/** How long the original images stay, for lists. */
export function imagesLeft(a: { originals_due_at: number | null; originals_deleted_at: number | null }, now = Date.now()): string {
  if (a.originals_deleted_at) return "Images deleted";
  if (!a.originals_due_at) return "Images kept";
  const days = Math.round((midnight(a.originals_due_at * 1000) - midnight(now)) / DAY);
  return days <= 0 ? "Images go today" : `Images kept ${plural(days, "more day")}`;
}

export const percent = (share: number, digits = 1) => `${(share * 100).toFixed(digits)}%`;
