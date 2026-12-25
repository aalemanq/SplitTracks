import { chromium } from "@playwright/test";
import assert from "node:assert/strict";
import path from "node:path";

const base = "http://127.0.0.1:4245";
const fixture =
  process.argv[2] || path.resolve("../app-data/fixtures/noise.wav");
const browser = await chromium.launch({ channel: "msedge", headless: true });
try {
  const page = await browser.newPage({
    viewport: { width: 1200, height: 900 },
    acceptDownloads: true,
  });
  const errors = [];
  page.on("pageerror", (err) => errors.push(String(err)));
  await page.goto(base);
  await page.getByText("NVIDIA CUDA").waitFor();
  assert.equal(
    (
      await page.request.get(base + "/api/session", {
        headers: { Origin: "https://example.invalid" },
      })
    ).status(),
    403,
  );
  assert.equal(
    (
      await page.request.post(base + "/api/projects", { data: "invalid" })
    ).status(),
    403,
  );
  await page
    .locator("input[type=file]")
    .setInputFiles(path.resolve("../app-data/fixtures/noise.wav"));
  await page.getByRole("button", { name: "Separate tracks" }).click();
  await page
    .getByRole("button", { name: "Cancel", exact: true })
    .click({ timeout: 15000 });
  await page
    .getByRole("heading", { name: "Cancelled", exact: true })
    .waitFor({ timeout: 90000 });
  const canceled = await (await page.request.get(base + "/api/session")).json();
  assert.equal(canceled.active.state, "cancelled");
  assert.equal(
    (
      await page.request.get(
        base + "/api/projects/" + canceled.active.id + "/artifacts/vocals",
      )
    ).status(),
    409,
  );
  await page.locator("input[type=file]").setInputFiles(fixture);
  await page.getByRole("button", { name: "Separate tracks" }).click();
  await page
    .getByRole("heading", { name: "Ready to play" })
    .waitFor({ timeout: 120000 });
  await page.getByRole("heading", { name: "Track mixer" }).waitFor();
  assert.equal(await page.locator(".stem").count(), 4);
  await page.getByRole("button", { name: "Load synchronized mixer" }).click();
  await page
    .getByRole("button", { name: "Play", exact: true })
    .waitFor({ timeout: 30000 });
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await page.getByRole("button", { name: "Pause", exact: true }).waitFor();
  await page.getByRole("button", { name: "Mute vocals" }).click();
  assert.equal(
    await page
      .getByRole("button", { name: "Mute vocals" })
      .getAttribute("aria-pressed"),
    "true",
  );
  await page.getByRole("button", { name: "Solo bass" }).click();
  await page.waitForTimeout(600);
  await page.getByRole("button", { name: "Pause", exact: true }).click();
  const downloadP = page.waitForEvent("download");
  await page.getByRole("link", { name: "Download all" }).click();
  const download = await downloadP;
  assert.equal(download.suggestedFilename(), "splittracks-stems.zip");
  await download.saveAs(path.resolve("../app-data/browser-test.zip"));
  await page.screenshot({
    path: path.resolve("../app-data/preview.png"),
    fullPage: true,
  });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.screenshot({
    path: path.resolve("../app-data/preview-mobile.png"),
    fullPage: true,
  });
  assert.equal(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
    true,
  );
  assert.deepEqual(errors, []);
  console.log(
    "PASS: actual Edge UI, secure boundary, cancel, CUDA separation, synchronized playback, mute/solo, download and narrow viewport.",
  );
} finally {
  await browser.close();
}
