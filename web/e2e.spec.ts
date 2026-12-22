import { test, expect } from "@playwright/test";
test("scan, transcribe, seek, edit", async ({ page }) => {
  test.setTimeout(120000);
  page.on("pageerror", (error) => console.error(error));
  await page.goto(process.env.TRANSCRIBER_TEST_URL ?? "http://127.0.0.1:8742");
  await page.getByText("Local session", { exact: false }).waitFor();
  await page
    .getByLabel("Root directory")
    .fill(process.env.TRANSCRIBER_TEST_DIR ?? process.env.LOCALAPPDATA + "\\Transcriber\\validation");
  await page.getByLabel("Root directory").press("Enter");
  await page.getByRole("checkbox", { name: /Speech test/ }).check();
  await page.getByText(/Transcribe selected/).click();
  await expect(
    page.getByText("completed", { exact: true }).filter({ visible: true }),
  ).toHaveCount(0);
  await expect(
    page.getByRole("button", { name: "Speech test.mp4" }),
  ).toBeVisible({ timeout: 80000 });
  await page
    .getByRole("button", { name: /Playback/ })
    .first()
    .click();
  await expect(page).toHaveURL(/playback\/.+id=/);
  await expect(page.getByLabel("Playback lead-in")).toHaveValue("0.25");
  await page
    .getByRole("button", { name: "thermal", exact: true })
    .nth(1)
    .click();
  await expect
    .poll(() => page.locator("video").evaluate((v) => v.currentTime))
    .toBeGreaterThan(29);
  await expect
    .poll(() => page.locator("video").evaluate((v) => v.paused))
    .toBe(false);
  await page
    .getByLabel("Playback lead-in")
    .selectOption({ label: "At the word" });
  await page.getByLabel("Find in transcript").fill("thermal");
  await page
    .getByRole("button", { name: "thermal", exact: true })
    .first()
    .click();
  await expect
    .poll(() => page.locator("video").evaluate((v) => v.currentTime))
    .toBeLessThan(2);
  await page.getByText("Edit a copy", { exact: true }).click();
  await page.getByLabel("Edited transcript").fill("Edited copy");
  await page.getByText("Save edit").click();
  await expect(page.getByText("Edit saved locally")).toBeVisible();
  await page.getByText(/Back to Transcriptions/).click();
  await page.getByRole("button", { name: "Settings" }).click();
  await expect(page.getByText("Save settings")).toBeVisible();
});
test("theme preference and help navigation", async ({ page }) => {
  await page.goto(process.env.TRANSCRIBER_TEST_URL ?? "http://127.0.0.1:8742");
  await page.getByText("Local session", { exact: false }).waitFor();
  const toggle = page.getByRole("switch", { name: "Dark mode" });
  await expect(toggle).toBeChecked();
  await expect(page.locator("html")).toHaveCSS("color-scheme", "dark");
  await toggle.click();
  await page.reload();
  await page.getByText("Local session", { exact: false }).waitFor();
  await expect(toggle).not.toBeChecked();
  await expect(page.locator("html")).toHaveCSS("color-scheme", "light");
  await page.getByRole("button", { name: "Help & Guide" }).click();
  await expect(
    page.getByRole("heading", { name: "Transcribe your first recording" }),
  ).toBeVisible();
  await page.getByText("What if GPU memory runs out?").click();
  await expect(page.getByText(/Close other GPU/)).toBeVisible();
  await toggle.click();
  await expect(page.locator("html")).toHaveCSS("color-scheme", "dark");
  await page.setViewportSize({ width: 375, height: 800 });
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(375);
  await page.getByRole("button", { name: "Transcriptions" }).click();
  await expect(page.getByLabel("Root directory")).toBeVisible();
});
