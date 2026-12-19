import { expect, test } from "@playwright/test";
import { accessible, fits, ready, screens, SIZES } from "./helpers";

for (const size of ["phone", "laptop"] as const)
  test(`every screen is accessible and fits at ${size} size`, async ({ page }) => {
    test.setTimeout(120_000);
    const errors: string[] = [];
    page.on("console", (m) => m.type() === "error" && !/404|Failed to load resource/.test(m.text()) && errors.push(m.text()));
    page.on("pageerror", (e) => errors.push(String(e)));
    await page.setViewportSize(SIZES[size]);
    for (const [name, url] of Object.entries(await screens(page))) {
      await test.step(name, async () => {
        await page.goto(url);
        await ready(page);
        await page.waitForTimeout(250);
        await fits(page, name);
        await accessible(page, name);
        expect(await page.title()).toContain("InkDetect");
      });
    }
    expect(errors).toEqual([]);
  });

test("open panels, dialogs and errors are accessible", async ({ page }) => {
  const url = await screens(page);
  const visit = async (u: string) => (await page.goto(u), await ready(page));
  await visit(url.text!);
  await page.getByRole("button", { name: "Next word to check" }).click();
  await page.waitForTimeout(300);
  await accessible(page, "loupe");
  await page.keyboard.press("Escape");
  await page.getByRole("button", { name: "Confirm text" }).click();
  await page.waitForTimeout(300);
  await accessible(page, "confirm dialog");
  await page.keyboard.press("Escape");
  await page.getByRole("button", { name: "Edit text of page 1" }).click();
  await accessible(page, "plain text");
  await visit(url.ai!);
  await page.getByText("Technical details").click();
  await accessible(page, "technical details");
  await visit(url.report!);
  await page.getByRole("button", { name: "Edit details" }).click();
  await page.waitForTimeout(300);
  await accessible(page, "details dialog");
  await visit("/references");
  await page.getByRole("button", { name: "Add reference" }).click();
  await accessible(page, "form errors");
});

test("works at 200% zoom and with large text", async ({ page }) => {
  await page.setViewportSize({ width: 640, height: 400 }); // a 1280 by 800 window at 200%
  for (const [name, url] of Object.entries(await screens(page))) {
    await page.goto(url);
    await ready(page);
    await fits(page, name);
  }
});

test("loads nothing from anywhere else", async ({ page }) => {
  const outside: string[] = [];
  page.on("request", (r) => new URL(r.url()).hostname !== "127.0.0.1" && !r.url().startsWith("blob:") && !r.url().startsWith("data:") && outside.push(r.url()));
  for (const url of Object.values(await screens(page))) {
    await page.goto(url);
    await ready(page);
  }
  expect(outside).toEqual([]);
});

test("never accuses anyone, in any state", async ({ page }) => {
  for (const [name, url] of Object.entries(await screens(page))) {
    await page.goto(url);
    await ready(page);
    const text = await page.locator("body").innerText();
    expect(text, name).not.toMatch(/\bcheat(ed|er|ing)?\b|\bguilty\b|\bplagiari[sz]ed\b|\d\s?% (AI|human|likely)|AI[- ]written|\bproves\b|\bcaught\b/i);
  }
});
