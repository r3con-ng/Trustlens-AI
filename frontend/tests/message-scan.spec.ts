import { expect, test } from "@playwright/test";

test("Message Check opens from the landing page and shows evidence beside the form on desktop", async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 900 });
  const requests: string[] = [];
  page.on("request", (request) => requests.push(request.url()));
  await page.goto("/");
  const brief = page.getByRole("region", { name: "Message check", exact: true });
  await brief.getByRole("link", { name: "Check a message" }).click();
  await expect(page).toHaveURL(/\/scan\/message$/);
  await expect(page.getByRole("main")).toBeFocused();

  const form = page.getByRole("region", { name: "Check a message", exact: true });
  const report = page.getByRole("region", { name: "Safety result" });
  const formBounds = await form.boundingBox();
  const reportBounds = await report.boundingBox();
  expect(reportBounds!.x).toBeGreaterThan(formBounds!.x + formBounds!.width);
  expect(reportBounds!.y).toBe(formBounds!.y);

  const draft = "Please share your OTP.\nCheck http://192.0.2.10/payment?ref=private-message-link";
  const input = form.getByRole("textbox", { name: "SMS or chat message" });
  await input.fill(draft);
  await form.getByRole("button", { name: "Check message" }).click();

  await expect(report.getByText("Suspicious message", { exact: true })).toBeVisible();
  await expect(report.getByRole("heading", { level: 2 })).toBeFocused();
  await expect(report.getByText("Request for a code or password", { exact: true })).toBeVisible();
  await expect(report.getByText("English", { exact: true })).toBeVisible();
  const links = report.getByRole("region", { name: "Embedded links" });
  await expect(links.getByText("192.0.2.10", { exact: true })).toBeVisible();
  await expect(links.getByText("Suspicious address", { exact: true })).toBeVisible();
  await expect(report.getByRole("link")).toHaveCount(0);
  await expect(report.getByText("private-message-link")).toHaveCount(0);
  await expect(report.getByRole("heading", { name: "Checks and availability" })).toBeVisible();
  await expect(report.getByRole("heading", { name: "What to verify" })).toBeVisible();
  expect(requests.filter((url) => new URL(url).origin !== new URL(page.url()).origin)).toEqual([]);
  await expect(input).toHaveValue(draft);
});

test("on a narrow screen the report is below the form and can switch to Hindi without resubmitting", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 750 });
  await page.emulateMedia({ colorScheme: "dark" });
  let scans = 0;
  page.on("request", (request) => {
    if (request.url().endsWith("/api/v1/analyze/message")) scans++;
  });
  await page.goto("/scan/message");
  const form = page.getByRole("region", { name: "Check a message", exact: true });
  const report = page.getByRole("region", { name: "Safety result" });
  const formBounds = await form.boundingBox();
  const reportBounds = await report.boundingBox();
  expect(reportBounds!.y).toBeGreaterThan(formBounds!.y + formBounds!.height);
  expect(reportBounds!.width).toBe(formBounds!.width);

  await form.getByRole("textbox").fill("अपना OTP भेजें।");
  await form.getByRole("button", { name: "Check message" }).click();
  await expect(report.getByText("Mixed scripts", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: /EN — Read in Hindi/ }).click();
  await expect(page.getByRole("heading", { name: "मैसेज की जाँच", level: 1 })).toBeVisible();
  await expect(page.getByText("कोड या पासवर्ड की माँग", { exact: true })).toBeVisible();
  await expect(page.getByText("मिली-जुली लिपियाँ", { exact: true })).toBeVisible();
  await page.evaluate(() => document.fonts.ready);
  await expect(page.locator("html")).toHaveJSProperty("scrollWidth", 320);
  await expect(page.locator("body")).toHaveCSS("background-color", "rgb(16, 23, 28)");
  expect(scans).toBe(1);
  await page.reload();
  await expect(page.getByRole("textbox", { name: "SMS या चैट का मैसेज" })).toHaveValue("");
});

test("blank or oversized messages are rejected and editing clears the last result", async ({ page }) => {
  await page.goto("/scan/message");
  let requests = 0;
  page.on("request", (request) => {
    if (request.url().endsWith("/api/v1/analyze/message")) requests++;
  });
  const input = page.getByRole("textbox", { name: "SMS or chat message" });
  const submit = page.getByRole("button", { name: "Check message" });
  await submit.click();
  await expect(page.getByRole("alert")).toHaveText("Enter a message to check.");
  await expect(input).toBeFocused();
  await input.fill("a".repeat(5001));
  await submit.click();
  await expect(page.getByRole("alert")).toHaveText("Enter a message of 5,000 characters or fewer.");
  await expect(input).toHaveAttribute("aria-invalid", "true");
  expect(requests).toBe(0);

  await input.fill("Hello, the meeting is tomorrow.");
  await submit.click();
  await expect(page.getByText("Inconclusive", { exact: true })).toBeVisible();
  await expect(page.getByText("No links found", { exact: true })).toBeVisible();
  await input.fill("See you at the meeting.");
  await expect(page.getByText("Inconclusive", { exact: true })).toHaveCount(0);
});
