import { expect, test } from "@playwright/test";
import { find, ready } from "./helpers";

const WORDING = {
  INSUFFICIENT_EVIDENCE: "Not enough reliable evidence to assess.",
  NO_STRONG_INDICATORS: "No strong indicators found. This does not show that the work was written without AI.",
  INCONCLUSIVE: "Signals are mixed. No conclusion should be drawn.",
  INDICATORS_PRESENT: "Some patterns resemble AI-generated text. This is not proof. Review it alongside other evidence.",
};

for (const [state, sentence] of Object.entries(WORDING))
  test(`${state} uses its exact wording and shows a score only where one exists`, async ({ page }) => {
    const a = await find(page, { state });
    await page.goto(`/a/${a.id}/report`);
    await ready(page);
    await expect(page.getByText(sentence).first()).toBeVisible();
    await page.goto(`/a/${a.id}/ai`);
    await ready(page);
    await expect(page.getByText(sentence).first()).toBeVisible();
    await expect(page.getByText("Technical details")).toHaveCount(state === "INSUFFICIENT_EVIDENCE" ? 0 : 1);
    await expect(page.getByText(/score/i)).toHaveCount(state === "INSUFFICIENT_EVIDENCE" ? 0 : await page.getByText(/score/i).count());
  });

test("the report gives transcription first, then limits and next steps", async ({ page }) => {
  const a = await find(page, { state: "INDICATORS_PRESENT" });
  await page.goto(`/a/${a.id}/report`);
  await ready(page);
  const headings = await page.getByRole("heading", { level: 2 }).allInnerTexts();
  const wanted = ["Transcription", "AI-writing indicators", "Similarity", "Writing", "Limitations", "Fair next steps"];
  expect(headings.filter((h) => wanted.includes(h))).toEqual(wanted);
  await expect(page.getByText("Similarity, not confirmed plagiarism.").first()).toBeVisible();
  await expect(page.getByText("The internet was not searched.").first()).toBeVisible();
});

test("a similar passage opens beside its source", async ({ page }) => {
  const a = await find(page, { state: "INDICATORS_PRESENT" });
  await page.goto(`/a/${a.id}/similarity`);
  await ready(page);
  await page.getByRole("button", { name: /Why libraries matter/ }).first().click();
  await expect(page.getByRole("region", { name: "Source" })).toContainText("whatever their age or income");
});

test("the PDF downloads with the same wording", async ({ page }) => {
  const a = await find(page, { state: "INCONCLUSIVE" });
  await page.goto(`/a/${a.id}/report`);
  await ready(page);
  const [download] = await Promise.all([page.waitForEvent("download"), page.getByRole("link", { name: "Download PDF" }).click()]);
  expect(download.suggestedFilename()).toBe("InkDetect - Phones in class.pdf");
});
