import { expect, test } from "@playwright/test";
import { ready, SIZES } from "./helpers";

test("the first screen puts the teacher's next task first", async ({ page }) => {
  await page.goto("/");
  await ready(page);
  const groups = await page.getByRole("heading", { level: 2 }).allInnerTexts();
  expect(groups.map((g) => g.replace(/\s*\d+$/, ""))).toEqual(["Text to check", "Could not be read", "Being read", "Reports"]);
  await page.getByRole("searchbox").fill("bus");
  await expect(page.getByRole("heading", { level: 2 })).toHaveCount(1);
  await page.getByRole("searchbox").fill("");
  await expect(page.getByText(/images kept 7 more days/).first()).toBeVisible();
  await page.getByRole("link", { name: /Library letter/ }).first().click();
  await expect(page).toHaveURL(/\/text$/);
});

test("the main menu works by keyboard, with a skip link first", async ({ page }) => {
  await page.goto("/");
  await ready(page);
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Skip to content" })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.locator("main")).toBeFocused();
  await page.getByRole("link", { name: "History" }).focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { level: 1, name: "History" })).toBeVisible();
  await expect(page.getByRole("link", { name: "History" })).toHaveAttribute("aria-current", "page");
});

test("files are listed in page order and can be moved and removed before upload", async ({ page }) => {
  await page.goto("/new");
  await ready(page);
  const png = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==", "base64");
  await page.getByLabel("Choose photos or PDFs").setInputFiles([0, 1, 2].map((i) => ({ name: `page ${10 - i}.png`, mimeType: "image/png", buffer: png })).concat({ name: "notes.docx", mimeType: "application/msword", buffer: png }));
  const rows = page.getByRole("list", { name: "Pages to upload" }).getByRole("listitem");
  await expect(rows).toHaveCount(3);
  await expect(rows.first()).toContainText("page 8.png");
  await expect(page.getByRole("alert")).toContainText("notes.docx");
  await rows.first().getByRole("button", { name: "Move page 8.png down" }).click();
  await expect(rows.first()).toContainText("page 9.png");
  await rows.first().getByRole("button", { name: "Remove page 9.png" }).click();
  await expect(rows).toHaveCount(2);
  // The server checks the contents, and its explanation is shown.
  await page.getByRole("button", { name: "Upload and read" }).click();
  await expect(page.getByRole("alert")).toContainText("too small to read");
  await expect(rows).toHaveCount(2);
});

test("history can be searched, and says so when nothing matches", async ({ page }) => {
  await page.goto("/history");
  await ready(page);
  await page.getByRole("searchbox").fill("volcano 8");
  await expect(page.getByRole("row")).toHaveCount(2);
  await page.getByRole("searchbox").fill("zzz");
  await expect(page.getByText("Nothing matches")).toBeVisible();
});

test("references can be added, checked and removed", async ({ page }) => {
  await page.goto("/references");
  await ready(page);
  await page.getByRole("button", { name: "Add reference" }).click();
  await expect(page.getByText("Give the reference a title.")).toBeVisible();
  await page.getByLabel("Title").fill("Encyclopedia entry");
  await page.getByLabel("Text", { exact: true }).fill("A volcano is an opening in the crust of a planet that lets hot lava, ash and gases escape from below the surface.");
  await page.getByRole("button", { name: "Add reference" }).click();
  await expect(page.getByRole("heading", { name: "Encyclopedia entry" })).toBeVisible();
  await page.getByRole("button", { name: "Remove Encyclopedia entry" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Remove reference" }).click();
  await expect(page.getByRole("heading", { name: "Encyclopedia entry" })).toHaveCount(0);
});

test("the deletion period can be changed, and shortening it asks first", async ({ page }) => {
  await page.goto("/settings");
  await ready(page);
  await page.getByLabel("Delete original images").selectOption("30");
  await expect(page.getByText("Saved")).toBeVisible();
  await page.getByLabel("Delete original images").selectOption("1");
  await expect(page.getByRole("dialog")).toContainText(/older than 1 day/);
  await page.getByRole("button", { name: "Cancel" }).click();
  await expect(page.getByLabel("Delete original images")).toHaveValue("30");
  await page.getByLabel("Delete original images").selectOption("7");
});

test("a server that stops is explained, and the page recovers", async ({ page }) => {
  await page.route("**/api/**", (r) => r.abort());
  await page.goto("/");
  await expect(page.getByRole("alert")).toContainText("InkDetect is not responding");
  await page.unroute("**/api/**");
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(page.getByRole("heading", { name: /Text to check/ })).toBeVisible();
});

test("menu and pages work on a phone", async ({ page }) => {
  await page.setViewportSize(SIZES.phone);
  await page.goto("/");
  await ready(page);
  await page.getByRole("link", { name: "References" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "References" })).toBeVisible();
});
