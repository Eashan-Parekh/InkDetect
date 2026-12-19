import { test } from "@playwright/test";
import { ready, screens, SIZES } from "./helpers";

/** Screenshots for design review: SHOTS=folder npx playwright test shots */
const folder = process.env.SHOTS;
test.skip(!folder, "only for design review");

for (const [size, viewport] of Object.entries(SIZES))
  test(`screens at ${size}`, async ({ page }) => {
    test.setTimeout(120_000);
    await page.setViewportSize(viewport);
    const only = process.env.ONLY?.split(",");
    for (const [name, url] of Object.entries(await screens(page))) {
      if (only && !only.includes(name)) continue;
      await page.goto(url);
      await ready(page);
      await page.waitForTimeout(250);
      await page.screenshot({ path: `${folder}/${name}-${size}.png`, fullPage: size !== "wide" });
    }
    if (!only || only.includes("loupe")) {
      await page.goto((await screens(page)).text!);
      await ready(page);
      await page.getByRole("button", { name: "Next word to check" }).click();
      await page.waitForTimeout(500);
      await page.screenshot({ path: `${folder}/loupe-${size}.png` });
      for (let i = 0; i < 9; i++) await page.keyboard.press("ArrowDown");
      await page.waitForTimeout(600);
      await page.screenshot({ path: `${folder}/loupe-later-${size}.png` });
    }
  });
