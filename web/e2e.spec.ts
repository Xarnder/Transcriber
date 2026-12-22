import { execFileSync } from "node:child_process";
import { test, expect } from "@playwright/test";
test("scan, transcribe, seek, edit", async ({ page }) => {
  test.setTimeout(120000);
  page.on("pageerror", (error) => console.error(error));
  await page.goto(process.env.TRANSCRIBER_TEST_URL ?? "http://127.0.0.1:8742");
  await page.getByText("Local session", { exact: false }).waitFor();
  await page
    .getByLabel("Root directory")
    .fill(
      process.env.TRANSCRIBER_TEST_DIR ??
        process.env.LOCALAPPDATA + "\\Transcriber\\validation",
    );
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
  const video = page.locator("video");
  await video.evaluate((v) => {
    v.pause();
    v.currentTime = 1.3;
  });
  const offset = page.getByLabel("Subtitle offset in seconds");
  const spoken = page.locator(".subtitles .speaking");
  await expect(spoken).toHaveText("thermal");
  await expect(spoken).toHaveCSS("background-color", "rgb(255, 223, 56)");
  await expect(spoken).toHaveCSS("color", "rgb(17, 21, 12)");
  const highlight = page.getByRole("button", { name: "Highlight spoken word" });
  await expect(highlight).toHaveAttribute("aria-pressed", "true");
  await highlight.click();
  await expect(spoken).toHaveCount(0);
  await expect(page.locator(".subtitles")).toContainText("thermal");
  await page.getByRole("button", { name: "Fullscreen", exact: true }).click();
  await expect
    .poll(() =>
      page.evaluate(() =>
        document.fullscreenElement?.contains(
          document.querySelector(".subtitles"),
        ),
      ),
    )
    .toBe(true);
  await expect(highlight).toHaveAttribute("aria-pressed", "false");
  await highlight.click();
  await expect(spoken).toHaveText("thermal");
  await expect(spoken).toHaveCSS("background-color", "rgb(255, 223, 56)");
  await page.getByRole("button", { name: /Later/ }).click();
  await expect(offset).toHaveValue("0.1");
  await page.keyboard.press("BracketRight");
  await expect(spoken).toHaveText("Their");
  await page.keyboard.press("BracketLeft");
  await page.getByRole("button", { name: /Earlier/ }).click();
  await expect(offset).toHaveValue("0");
  await offset.fill("-0.5");
  await offset.press("Enter");
  await expect(spoken).toHaveText("behavior");
  expect(await video.evaluate((v) => v.currentTime)).toBeCloseTo(1.3);
  await page.keyboard.press("c");
  await expect(page.locator(".subtitles")).toHaveCount(0);
  await page.keyboard.press("c");
  await page.getByRole("button", { name: "Reset", exact: true }).click();
  await expect(spoken).toHaveText("thermal");
  await page.keyboard.press("Space");
  await expect.poll(() => video.evaluate((v) => v.paused)).toBe(false);
  await expect
    .poll(() => video.evaluate((v) => v.currentTime))
    .toBeGreaterThan(1.5);
  await expect(spoken).toHaveText("behavior");
  await expect(spoken).toHaveCSS("background-color", "rgb(255, 223, 56)");
  await page.keyboard.press("Space");
  await expect.poll(() => video.evaluate((v) => v.paused)).toBe(true);
  await video.evaluate((v) => {
    v.currentTime = 30.65;
  });
  await expect(spoken).toHaveText("thermal");
  await page.keyboard.press("f");
  await expect
    .poll(() => page.evaluate(() => document.fullscreenElement === null))
    .toBe(true);
  await offset.fill("0.75");
  await offset.press("Enter");
  await page.keyboard.press("h");
  await expect(highlight).toHaveAttribute("aria-pressed", "false");
  await page.reload();
  await expect(offset).toHaveValue("0.75");
  await expect(highlight).toHaveAttribute("aria-pressed", "false");
  await page.getByRole("button", { name: "Reset", exact: true }).click();
  await page.evaluate(() => {
    Element.prototype.requestFullscreen = () =>
      Promise.reject(new Error("Unavailable"));
  });
  await page.getByRole("button", { name: "Fullscreen", exact: true }).click();
  await expect(page.getByText(/Fullscreen unavailable/)).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(
    page.getByRole("button", { name: "Fullscreen", exact: true }),
  ).toBeVisible();
  await page.getByText("Edit a copy", { exact: true }).click();
  await page.getByLabel("Edited transcript").fill("Edited copy");
  await page.getByText("Save edit").click();
  await expect(page.getByText("Edit saved locally")).toBeVisible();
  await page.getByText(/Back to Transcriptions/).click();
  const home = process.env.TRANSCRIBER_TEST_HOME;
  if (home && process.env.TRANSCRIBER_TEST_PYTHON) {
    const button = (name: string) =>
      page.getByRole("button", { name, exact: true });
    await button("Transcribe AI Editor").click();
    await page.getByRole("checkbox", { name: /Speech test/ }).check();
    await button("New version").click();
    await page.getByLabel("Source", { exact: true }).selectOption("manual");
    await button("Review batch").click();
    await button("Create version").click();
    await expect(button("Waiting for Codex")).toBeVisible();
    execFileSync(
      process.env.TRANSCRIBER_TEST_PYTHON,
      [
        "-c",
        [
          "from editor_store import Editor",
          "import sys",
          "s=Editor(sys.argv[1])",
          "with s.db() as db: token,=db.execute('select token from batches').fetchone()",
          "key=s.claim(token,'fixture')['claim']",
          "assert s.read(key,'fixture',1)['text']=='Edited copy'",
          "s.submit(key,'fixture','<b>Summary test</b>')",
        ].join("\n"),
        home,
      ],
      { cwd: ".." },
    );
    await button("Open result").click();
    await expect(page.locator("dialog[open] pre")).toHaveText([
      "Edited copy",
      "<b>Summary test</b>",
    ]);
    await button("Close").click();
    await page.reload();
    await button("Transcribe AI Editor").click();
    await expect(button("Open result")).toBeVisible();
    await button("Select all").click();
    await button("New version").click();
    await page.getByLabel("Source", { exact: true }).selectOption({ index: 2 });
    await button("Review batch").click();
    await expect(page.getByText(/1 eligible/)).toBeVisible();
    await button("Cancel").click();
  }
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
