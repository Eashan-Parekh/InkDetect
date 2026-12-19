import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";
import { accessible, ready } from "./helpers";

/** The complete path with the real worker and models: LIVE=1 npx playwright test */
const fixture = (n: string) => new URL(`../../tests/fixtures/${n}`, import.meta.url).pathname;

test("from empty app to deleted assignment, with handwriting", async ({ page }) => {
  await page.goto("/");
  await ready(page);
  await expect(page.getByText("No assignments yet")).toBeVisible();
  await accessible(page, "empty");
  for (const url of ["/history", "/references"]) {
    await page.goto(url);
    await ready(page);
    await accessible(page, `empty ${url}`);
  }

  await page.goto("/references");
  await page.getByLabel("Title").fill("Council page");
  await page.getByLabel("Text", { exact: true }).fill("Public libraries give everyone free access to information, whatever their age or income. They lend books and run classes.");
  await page.getByRole("button", { name: "Add reference" }).click();

  await page.goto("/new");
  await page.getByLabel("Choose photos or PDFs").setInputFiles([fixture("library-1.jpg"), fixture("library-2.jpg")]);
  await page.getByLabel("Title").fill("Library letter");
  await page.getByLabel("Student label").fill("Student 1");
  await page.getByRole("button", { name: "Upload and read" }).click();
  await expect(page.getByRole("progressbar")).toBeVisible();
  await expect(page).toHaveURL(/\/text$/, { timeout: 120_000 });
  await ready(page);
  const text = page.getByRole("region", { name: "Text" });
  for (const word of ["familys", "insted", "beleive"]) await expect(text).toContainText(word);

  while (await page.getByRole("button", { name: "Next word to check" }).isEnabled()) {
    await page.getByRole("button", { name: "Next word to check" }).click();
    await page.keyboard.press("Enter");
  }
  await page.getByRole("button", { name: "Confirm text" }).click();
  await expect(page).toHaveURL(/\/report$/, { timeout: 120_000 });
  await ready(page);
  await expect(page.getByText("Similarity, not confirmed plagiarism.").first()).toBeVisible();
  await expect(page.getByText(/could not run/)).toHaveCount(0);

  const [download] = await Promise.all([page.waitForEvent("download"), page.getByRole("link", { name: "Download PDF" }).click()]);
  expect(readFileSync((await download.path())!).subarray(0, 5).toString()).toBe("%PDF-");

  await page.getByRole("button", { name: "Delete assignment" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Delete assignment" }).click();
  await expect(page.getByText("No assignments yet")).toBeVisible();
  const folder = ((await (await page.request.get("/api/settings")).json()) as { folder: string }).folder;
  expect(execFileSync("sh", ["-c", `grep -rlE "grandfather|Student 1" "${folder}" || true`]).toString()).toBe("");
});
