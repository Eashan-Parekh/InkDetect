import { expect, test } from "@playwright/test";
import { checkEverything, find, ready } from "./helpers";

test.describe.configure({ mode: "serial" });

test.beforeEach(async ({ page }) => {
  const a = await find(page, { title: "Library letter", status: "review" });
  await page.goto(`/a/${a.id}/text`);
  await ready(page);
});

const left = async (page: import("@playwright/test").Page) => Number((await page.getByTestId("words-left").innerText()).match(/\d+/)?.[0] ?? 0);

test("words can be checked from the keyboard alone", async ({ page }) => {
  const before = await left(page);
  expect(before).toBeGreaterThan(5);
  await page.getByRole("button", { name: "Next word to check" }).focus();
  await page.keyboard.press("Enter");
  const box = page.getByRole("textbox", { name: "Text of this word" });
  await expect(box).toBeFocused();
  const first = await box.inputValue();
  await page.keyboard.press("Enter"); // keep it as it is and move on
  await expect.poll(() => left(page)).toBe(before - 1);
  await expect(box).toBeFocused();
  expect(await box.inputValue()).not.toBe(first);

  await box.fill("corrected");
  await page.keyboard.press("Enter");
  await expect.poll(() => left(page)).toBe(before - 2);
  await expect(page.getByRole("region", { name: "Text" })).toContainText("corrected");
  await page.keyboard.press("Escape");
  await expect(box).toHaveCount(0);
});

test("changes are saved and survive a reload", async ({ page }) => {
  await expect(page.getByRole("region", { name: "Text" })).toContainText("corrected");
  const before = await left(page);
  await page.reload();
  await ready(page);
  expect(await left(page)).toBe(before);
});

test("choosing a word shows its place on the page", async ({ page }) => {
  await page.getByRole("region", { name: "Text" }).getByRole("button", { name: /grandfather|library/i }).first().click();
  await expect(page.getByRole("img", { name: /This word on the page/ })).toBeVisible();
  await expect(page.getByTestId("word-on-page")).toBeVisible();
});

test("a whole page can be edited as plain text", async ({ page }) => {
  await page.getByRole("button", { name: "Edit text of page 2" }).click();
  const area = page.getByRole("textbox", { name: "Text of page 2" });
  await area.fill((await area.inputValue()) + "\n\nOne more line.");
  await page.getByRole("button", { name: "Save text" }).click();
  await expect(page.getByRole("region", { name: "Text" })).toContainText("One more line.");
});

test("a failed save is reported and nothing is lost", async ({ page }) => {
  await page.route("**/text", (r) => (r.request().method() === "PUT" ? r.abort() : r.continue()));
  await page.locator("button[data-word]").first().click();
  const box = page.getByRole("textbox", { name: "Text of this word" });
  await box.fill("unsaved");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("alert")).toContainText("not responding");
  await expect(page.getByRole("region", { name: "Text" })).toContainText("unsaved");
  await page.unroute("**/text");
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(page.getByRole("alert")).toHaveCount(0);
});

test("confirming warns about words that were not checked", async ({ page }) => {
  await page.getByRole("button", { name: "Confirm text" }).click();
  const dialog = page.getByRole("dialog");
  await expect(dialog).toContainText(/still highlighted/);
  await dialog.getByRole("button", { name: "Keep checking" }).click();
  await expect(dialog).toBeHidden();
});

test("a page read by only one reader says so", async ({ page }) => {
  await page.route(/\/api\/assignments\/[0-9a-z]+$/, async (route) => {
    const answer = await route.fetch();
    const body = await answer.json();
    Object.assign(body.page_list[0].reading.quality, { readers: "one reader", note: "second_reader_missing" });
    await route.fulfill({ response: answer, json: body });
  });
  await page.reload();
  const notice = page.getByRole("status").filter({ hasText: "read by only one of the two readers" });
  await expect(notice).toContainText("not installed");
  await expect(notice).toContainText("twice as many mistakes");
});

test("Settings explains how to install something that is missing", async ({ page }) => {
  await page.route("**/api/settings", async (route) => {
    const answer = await route.fetch();
    const body = await answer.json();
    Object.assign(body.models[1], { installed: false, bytes: 0 });
    await route.fulfill({ response: answer, json: body });
  });
  await page.goto("/settings");
  await expect(page.getByText("Not installed", { exact: true })).toBeVisible();
  await expect(page.getByText("scripts/setup.sh")).toBeVisible();
});

test("when everything is checked, it still asks for one look at each line", async ({ page }) => {
  await expect(page.getByText(/left out without a mark/)).toHaveCount(0);
  await checkEverything(page);
  await expect(page.getByText(/left out without a mark/)).toBeVisible();
});
