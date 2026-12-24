import { expect, test } from "@playwright/test";

const intakePath = "/api/v1/audio/intake";
const wav = Buffer.concat([Buffer.from("RIFF\0\0\0\0WAVEfmt \x10\0\0\0"), Buffer.alloc(100)]);

test("audio intake requires explicit consent and reveals unavailable transcription without a fake assessment", async ({ page }) => {
  let audioRequests = 0;
  const origins = new Set<string>();
  await page.addInitScript(() => {
    const append = FormData.prototype.append as (...args: unknown[]) => void;
    (window as unknown as { __fileNames: string[] }).__fileNames = [];
    (FormData.prototype as { append: (...args: unknown[]) => void }).append = function (...args: unknown[]) {
      if (typeof args[2] === "string") (window as unknown as { __fileNames: string[] }).__fileNames.push(args[2]);
      return append.apply(this, args);
    };
  });
  page.on("request", (request) => {
    origins.add(new URL(request.url()).origin);
    if (request.url().endsWith(intakePath)) audioRequests++;
  });
  await page.goto("/scan/call");
  await page.getByRole("link", { name: "Have a recording? See audio intake limits" }).click();
  await expect(page).toHaveURL(/\/scan\/audio$/);

  const form = page.getByRole("region", { name: "Validate an audio file" });
  await form.locator('input[type="file"]').setInputFiles({ name: "private-call-recording.wav", mimeType: "audio/wav", buffer: wav });

  await form.getByRole("button", { name: "Validate audio file" }).click();
  await expect(page.getByRole("alert")).toHaveText("Tick the consent box before validating an audio file.");
  expect(audioRequests).toBe(0);

  await form.getByRole("checkbox", { name: /I consent to in-memory format validation/ }).check();
  await form.getByRole("button", { name: "Validate audio file" }).click();

  const result = page.getByRole("region", { name: "Audio intake result" });
  await expect(result.getByText("Audio transcription is not available", { exact: true })).toBeVisible();
  await expect(result.getByText("WAV", { exact: true })).toBeVisible();
  await expect(result.getByText("Explicit consent recorded")).toBeVisible();
  await expect(result.getByText("Local speech-to-text", { exact: true })).toBeVisible();
  await expect(result.getByRole("link", { name: "Open the call transcript scanner" })).toBeVisible();
  await expect(result.getByText("Suspicious wording")).toHaveCount(0);
  await expect(result.getByText("Risk score")).toHaveCount(0);
  expect(audioRequests).toBe(1);
  expect(await page.evaluate(() => (window as unknown as { __fileNames: string[] }).__fileNames)).toEqual(["recording.wav"]);
  expect([...origins]).toEqual([new URL(page.url()).origin]);
});

test("audio intake rejects unsupported files and oversized uploads before decoding", async ({ page }) => {
  let scans = 0;
  page.on("request", (request) => {
    if (request.url().endsWith(intakePath)) scans++;
  });
  await page.goto("/scan/audio");
  const form = page.getByRole("region", { name: "Validate an audio file" });
  await form.getByRole("checkbox", { name: /I consent to in-memory format validation/ }).check();
  const file = form.locator('input[type="file"]');
  const submit = form.getByRole("button", { name: "Validate audio file" });
  const alert = page.getByRole("alert");

  await file.setInputFiles({ name: "fake.wav", mimeType: "audio/wav", buffer: Buffer.from("<html>private-marker</html>" + "\0".repeat(100)) });
  await submit.click();
  await expect(alert).toHaveText(/Only WAV, MP3, OGG, FLAC, M4A, and WebM/);
  expect(scans).toBe(1);

  await file.setInputFiles({ name: "too-large.wav", mimeType: "audio/wav", buffer: Buffer.alloc(4 * 1024 * 1024 + 1) });
  await submit.click();
  await expect(alert).toHaveText("Choose an audio file of 4 MiB or smaller.");
  expect(scans).toBe(1);
});
