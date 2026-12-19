import { expect, test } from "@playwright/test";
import { find, ready } from "./helpers";

// Runs last, because the other files use the assignment it deletes.
test("deleting an assignment asks first, then removes it", async ({ page }) => {
  const a = await find(page, { title: "Photo from the bus" });
  await page.goto(`/a/${a.id}`);
  await ready(page);
  await page.getByRole("button", { name: "Delete assignment" }).click();
  const dialog = page.getByRole("dialog");
  await expect(dialog).toContainText("cannot be undone");
  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();
  await page.getByRole("button", { name: "Delete assignment" }).click();
  await dialog.getByRole("button", { name: "Delete assignment" }).click();
  await expect(page).toHaveURL("/");
  await expect(page.getByText("Photo from the bus")).toHaveCount(0);
});
