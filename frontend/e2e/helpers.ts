import AxeBuilder from "@axe-core/playwright";
import { expect, type Page } from "@playwright/test";
import type { Assignment } from "../src/lib/api";

export const SIZES = { phone: { width: 375, height: 812 }, tablet: { width: 820, height: 1100 }, laptop: { width: 1280, height: 800 }, wide: { width: 1680, height: 1050 } };

/** Find a demo assignment by its status, and for finished ones by its result. */
export async function find(page: Page, want: Partial<Pick<Assignment, "status">> & { state?: string; title?: string }): Promise<Assignment> {
  const { assignments } = (await (await page.request.get("/api/assignments")).json()) as { assignments: Assignment[] };
  const found = assignments.find((a) => (!want.status || a.status === want.status) && (!want.state || a.report?.state === want.state) && (!want.title || a.title === want.title));
  if (!found) throw new Error(`no demo assignment for ${JSON.stringify(want)}`);
  return found;
}

/** Every address in the app, by the name used in screenshots. */
export async function screens(page: Page): Promise<Record<string, string>> {
  const by = async (want: Parameters<typeof find>[1]) => (await find(page, want)).id;
  const present = await by({ state: "INDICATORS_PRESENT" });
  const short = await by({ state: "INSUFFICIENT_EVIDENCE" });
  return {
    assignments: "/",
    new: "/new",
    reading: `/a/${await by({ status: "reading", title: "Phones in class" })}`,
    failed: `/a/${await by({ status: "failed" })}`,
    text: `/a/${await by({ status: "review" })}/text`,
    report: `/a/${present}/report`,
    "report-mixed": `/a/${await by({ state: "INCONCLUSIVE" })}/report`,
    "report-none": `/a/${await by({ state: "NO_STRONG_INDICATORS" })}/report`,
    "report-short": `/a/${short}/report`,
    ai: `/a/${present}/ai`,
    "ai-short": `/a/${short}/ai`,
    similarity: `/a/${present}/similarity`,
    writing: `/a/${present}/writing`,
    history: "/history",
    references: "/references",
    settings: "/settings",
    missing: "/a/doesnotexist",
  };
}

export async function ready(page: Page) {
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expect(page.getByRole("status", { name: "Loading" })).toHaveCount(0);
  await page.evaluate(() => document.fonts.ready);
}

export async function accessible(page: Page, where: string) {
  const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"]).analyze();
  expect.soft(violations.map((v) => `${where}: ${v.id} (${v.nodes.length}) ${v.nodes[0]?.target} ${v.nodes[0]?.failureSummary?.split("\n")[1] ?? ""}`)).toEqual([]);
}

/** Nothing may be wider than the window, and no control may be too small to hit. */
export async function fits(page: Page, where: string) {
  const problems = await page.evaluate(() => {
    const out: string[] = [];
    const root = document.documentElement;
    if (root.scrollWidth > root.clientWidth + 1) {
      const wide = [...document.querySelectorAll("body *")].filter((e) => e.getBoundingClientRect().right > root.clientWidth + 1 && !e.closest("[data-scrolls]"));
      out.push(`page scrolls sideways (${root.scrollWidth} > ${root.clientWidth}): ${wide.slice(0, 3).map((e) => `${e.tagName}.${(e.getAttribute("class") ?? "").slice(0, 40)}`).join(" | ")}`);
    }
    for (const e of document.querySelectorAll<HTMLElement>("button, a[href], input:not([type=file]), select, textarea, summary")) {
      const r = e.getBoundingClientRect();
      const inline = getComputedStyle(e).display === "inline" || e.closest("[data-inline]");
      // Links and marks inside running text follow the line height; every other control on a small screen is at least 44 px tall.
      const least = innerWidth < 768 && e.matches("button, select, summary, input:not([type=checkbox]):not([type=radio])") ? 44 : 24;
      if (r.width && r.height && !inline && (r.height < least || r.width < 24)) out.push(`small target: ${e.textContent?.trim().slice(0, 30) || e.getAttribute("aria-label")} ${Math.round(r.width)}x${Math.round(r.height)}`);
    }
    return out;
  });
  expect.soft(problems.map((p) => `${where}: ${p}`)).toEqual([]);
}

/** Step through every place left to check, accepting each reading with the Enter key. */
export async function checkEverything(page: Page) {
  const left = async () => Number((await page.getByTestId("words-left").innerText()).match(/\d+/)?.[0] ?? 0);
  let before = await left();
  if (!before) return;
  await page.getByRole("button", { name: "Next word to check" }).click();
  while (before) {
    await page.keyboard.press("Enter");
    await expect.poll(left).toBeLessThan(before);
    before = await left();
  }
}
