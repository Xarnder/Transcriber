import { test, expect } from "@playwright/test";
test("scan, transcribe, seek, edit", async ({ page }) => {
  test.setTimeout(120000);
  page.on("pageerror", (error) => console.error(error));
  await page.goto("http://127.0.0.1:8742");
  await page.getByText("Local session", { exact: false }).waitFor();
  await page
    .getByLabel("Root directory")
    .fill(process.env.LOCALAPPDATA + "\\Transcriber\\validation");
  await page.getByLabel("Root directory").press("Enter");
  await page.getByRole("checkbox", { name: /Speech test/ }).check();
  await page.getByText(/Transcribe selected/).click();
  await expect(
    page.getByText("completed", { exact: true }).filter({ visible: true }),
  ).toHaveCount(0);
  await expect(
    page.getByRole("button", { name: "Speech test.mp4" }),
  ).toBeVisible({ timeout: 80000 });
  await page.getByRole("button", { name: "Speech test.mp4" }).click();
  await page
    .getByRole("button", { name: "thermal", exact: true })
    .nth(1)
    .click();
  await expect
    .poll(() => page.locator("video").evaluate((v) => v.currentTime))
    .toBeGreaterThan(29);
  await page.getByLabel("Edited transcript").fill("Edited copy");
  await page.getByText("Save edit").click();
  await expect(
    page.getByRole("dialog").getByText("Edit saved locally"),
  ).toBeVisible();
  await page.getByText("Close", { exact: true }).last().click();
  await page.getByRole("button", { name: "Settings" }).click();
  await expect(page.getByText("Save settings")).toBeVisible();
});
