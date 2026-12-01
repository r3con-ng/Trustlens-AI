import { expect, test } from "@playwright/test";

const analysisPath = "/api/v1/analyze/call-transcript";

test("Call Transcript opens from the landing page and shows evidence beside the form on desktop", async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 900 });
  const requestUrls: string[] = [];
  page.on("request", (request) => requestUrls.push(request.url()));
  await page.goto("/");
  const brief = page.getByRole("region", { name: "Call transcript", exact: true });
  await brief.getByRole("link", { name: "Check a transcript" }).click();
  await expect(page).toHaveURL(/\/scan\/call$/);
  await expect(page.getByRole("main")).toBeFocused();

  const draft = [
    "Caller: I'm calling from the police.",
    "Caller: You will be arrested unless you pay.",
    "Caller: Check http://192.0.2.10/payment?ref=private-transcript-link",
  ].join("\n");
  const form = page.getByRole("region", { name: "Check a transcript" });
  const input = form.getByRole("textbox", { name: "Written call transcript" });
  await input.fill(draft);
  await form.getByRole("button", { name: "Check transcript" }).click();

  const report = page.getByRole("region", { name: "Safety result" });
  await expect(report.getByText("Suspicious wording", { exact: true })).toBeVisible();
  await expect(report.getByRole("heading", { level: 2 })).toBeFocused();
  await expect(report.getByText("Claim of authority", { exact: true })).toBeVisible();
  await expect(report.getByText("Threat of arrest or custody", { exact: true })).toBeVisible();
  await expect(report.getByText("Payment or transfer request", { exact: true })).toBeVisible();
  await expect(report.getByText(/verify the caller's identity/)).toBeVisible();
  const links = report.getByRole("region", { name: "Embedded links" });
  await expect(links.getByText("192.0.2.10", { exact: true })).toBeVisible();
  await expect(report.getByRole("link")).toHaveCount(0);
  await expect(report.getByText("private-transcript-link")).toHaveCount(0);
  await expect(input).toHaveValue(draft);
  expect(requestUrls.filter((url) => new URL(url).origin !== new URL(page.url()).origin)).toEqual([]);

  const formBounds = await form.boundingBox();
  const reportBounds = await report.boundingBox();
  expect(reportBounds!.x).toBeGreaterThan(formBounds!.x + formBounds!.width);
  expect(reportBounds!.y).toBe(formBounds!.y);
});

test("on a phone the translated report stays below the form without resubmitting the transcript", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 750 });
  await page.emulateMedia({ colorScheme: "dark" });
  let scans = 0;
  page.on("request", (request) => {
    if (request.url().endsWith(analysisPath)) scans++;
  });
  await page.goto("/scan/call");
  const draft = "मैं पुलिस से बोल रहा हूँ। आपको गिरफ़्तार किया जाएगा। किसी को इस कॉल के बारे में मत बताइए।";
  await page.getByRole("textbox", { name: "Written call transcript" }).fill(draft);
  await page.getByRole("button", { name: "Check transcript" }).click();
  await expect(page.getByRole("region", { name: "Safety result" }).getByText("Hindi", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: /EN — Read in Hindi/ }).click();

  const form = page.getByRole("region", { name: "लिखित बातचीत की जाँच करें" });
  const report = page.getByRole("region", { name: "जाँच का नतीजा" });
  await expect(report.getByText("बातचीत में संदिग्ध संकेत", { exact: true })).toBeVisible();
  await expect(report.getByText("गिरफ़्तारी या हिरासत की धमकी", { exact: true })).toBeVisible();
  await expect(form.getByRole("textbox", { name: "कॉल का टेक्स्ट" })).toHaveValue(draft);
  expect(scans).toBe(1);

  await page.evaluate(async () => { await document.fonts.ready; });
  const formBounds = await form.boundingBox();
  const reportBounds = await report.boundingBox();
  expect(reportBounds!.y).toBeGreaterThan(formBounds!.y + formBounds!.height);
  expect(reportBounds!.width).toBe(formBounds!.width);
  await expect(page.locator("html")).toHaveJSProperty("scrollWidth", 320);

  await page.reload();
  await expect(page.getByRole("textbox", { name: "कॉल का टेक्स्ट" })).toHaveValue("");
});

test("transcript validation counts Unicode characters and shows API errors in the form", async ({ page }) => {
  let scans = 0;
  page.on("request", (request) => {
    if (request.url().endsWith(analysisPath)) scans++;
  });
  await page.goto("/scan/call");
  const input = page.getByRole("textbox", { name: "Written call transcript" });
  const submit = page.getByRole("button", { name: "Check transcript" });
  const alert = page.getByRole("alert");
  await submit.click();
  await expect(alert).toHaveText("Enter a written call transcript to check.");
  await expect(input).toBeFocused();

  const atLimit = "🙂".repeat(10_000);
  const tooLong = "Enter a transcript of 10,000 characters or fewer.";
  await input.fill(`${atLimit}🙂`);
  await submit.click();
  await expect(alert).toHaveText(tooLong);
  expect(scans).toBe(0);

  await page.route(`**${analysisPath}`, (route) => route.fulfill({
    status: 422,
    json: { detail: { code: "transcript_too_long" } },
  }), { times: 1 });
  await input.fill(atLimit);
  await submit.click();
  await expect(alert).toHaveText(tooLong);
  await expect(input).toHaveAttribute("aria-invalid", "true");
  await expect(input).toBeFocused();
  expect(scans).toBe(1);

  await submit.click();
  await expect(page.getByText("Inconclusive", { exact: true })).toBeVisible();
  expect(scans).toBe(2);
});
