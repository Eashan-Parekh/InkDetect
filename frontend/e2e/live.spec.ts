import { execFileSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { expect, type Page, test } from "@playwright/test";
import { accessible, checkEverything, ready } from "./helpers";

/** The complete path with the real worker and models, for every kind of file: LIVE=1 npx playwright test */
const fixture = (n: string) => new URL(`../../tests/fixtures/${n}`, import.meta.url).pathname;

const COUNCIL = "Public libraries give everyone free access to information, whatever their age or income. They lend books and run classes.";
const ours = { headers: { "x-inkdetect": "1" } };

/** Work left behind by a test that failed must not change the result of the next one. */
test.beforeEach(async ({ request }) => {
  const { assignments } = (await (await request.get("/api/assignments")).json()) as { assignments: { id: string }[] };
  for (const a of assignments) expect((await request.delete(`/api/assignments/${a.id}`, ours)).ok()).toBe(true);
});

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
  await page.getByLabel("Text", { exact: true }).fill(COUNCIL);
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
  for (const word of ["familys", "beleive"]) await expect(text).toContainText(word);
  // The second reader corrects "insted" on this page (see test_every_misspelling_survives_reading). The student's own
  // spelling must still be offered at that word, so that the teacher can put it back.
  if (!(await text.innerText()).includes("insted")) {
    await text.getByRole("button", { name: /^instead/ }).click();
    await page.getByRole("region", { name: "Selected word" }).getByRole("button", { name: "insted", exact: true }).click();
    await page.keyboard.press("Escape");
  }
  await expect(text).toContainText("insted of eight");

  await finish(page, true);
});

/** Check every marked word, confirm, read the report, save the PDF and delete everything. */
async function finish(page: Page, similar: boolean) {
  await checkEverything(page);
  await page.getByRole("button", { name: "Confirm text" }).click();
  await expect(page).toHaveURL(/\/report$/, { timeout: 120_000 });
  await ready(page);
  await expect(page.getByText(similar ? "Similarity, not confirmed plagiarism." : "No similar passages found in the documents on this Mac.").first()).toBeVisible();
  await expect(page.getByText(/could not run/)).toHaveCount(0);

  const [download] = await Promise.all([page.waitForEvent("download"), page.getByRole("link", { name: "Download PDF" }).click()]);
  expect(readFileSync((await download.path())!).subarray(0, 5).toString()).toBe("%PDF-");

  await page.getByRole("button", { name: "Delete assignment" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Delete assignment" }).click();
  await expect(page.getByText("No assignments yet")).toBeVisible();
  const folder = ((await (await page.request.get("/api/settings")).json()) as { folder: string }).folder;
  expect(execFileSync("sh", ["-c", `grep -rlE "grandfather|My mum works|Student 1" "${folder}" || true`]).toString()).toBe("");
}

test.describe("other kinds of file", () => {
  let folder = "";
  let files: Record<string, string[]> = {};
  test.beforeAll(() => {
    folder = mkdtempSync(join(tmpdir(), "inkdetect-inputs-"));
    files = JSON.parse(execFileSync("../.venv/bin/python", ["../tests/demo.py", "inputs", folder]).toString());
  });
  test.beforeEach(async ({ request }) => {
    const { sources } = (await (await request.get("/api/sources")).json()) as { sources: unknown[] };
    if (!sources.length) expect((await request.post("/api/sources", { ...ours, data: { title: "Council page", text: COUNCIL } })).ok()).toBe(true);
  });
  test.afterAll(() => rmSync(folder, { recursive: true, force: true }));

  for (const kind of ["handwriting image", "printed scan", "text PDF", "scanned PDF"])
    test(kind, async ({ page }) => {
      await page.goto("/new");
      await page.getByLabel("Choose photos or PDFs").setInputFiles(files[kind]!.map((f) => join(folder, f)));
      await page.getByLabel("Student label").fill("Student 1");
      await page.getByRole("button", { name: "Upload and read" }).click();
      await expect(page).toHaveURL(/\/text$/, { timeout: 120_000 });
      await ready(page);
      await expect(page.getByRole("region", { name: "Text" })).toContainText("volunteers could help");
      if (kind === "scanned PDF") await expect(page.getByRole("region", { name: "Text" })).toContainText("a wet Sunday");
      await finish(page, kind === "scanned PDF"); // its second page quotes the reference added above
    });
});
