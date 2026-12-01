import { expect, test } from "@playwright/test";

const endpoint = "**/api/v1/analyze/url";

test("the landing page opens a stacked scanner with evidence from FastAPI", async ({ page }) => {
  const requests: string[] = [];
  page.on("request", (request) => requests.push(request.url()));
  await page.goto("/");
  const urlBrief = page.getByRole("region", { name: "URL check", exact: true });
  await urlBrief.getByRole("link", { name: "Check a link" }).click();
  await expect(page).toHaveURL(/\/scan\/url$/);
  await expect(page.getByRole("main")).toBeFocused();
  await expect(page.getByRole("heading", { name: "URL check", level: 1 })).toBeVisible();

  const form = page.getByRole("region", { name: "Check a web address" });
  const report = page.getByRole("region", { name: "Safety result" });
  const formBounds = await form.boundingBox();
  const reportBounds = await report.boundingBox();
  expect(reportBounds!.y).toBeGreaterThan(formBounds!.y + formBounds!.height);
  expect(reportBounds!.width).toBe(formBounds!.width);

  const input = form.getByRole("textbox", { name: "Web address" });
  await input.fill("http://192.0.2.10/payment?ref=private-query-token");
  await input.press("Enter");
  await expect(report.getByText("Suspicious address", { exact: true })).toBeVisible();
  await expect(report.getByRole("heading", { name: "Safety result" })).toBeFocused();
  await expect(report.getByText("192.0.2.10", { exact: true })).toBeVisible();
  await expect(report.getByText("private-query-token")).toHaveCount(0);
  await expect(report.getByRole("link")).toHaveCount(0);
  await expect(report.getByText("HTTP address")).toBeVisible();
  await expect(report.getByText("IP address as the host")).toBeVisible();
  await expect(report.getByText("URLhaus reputation", { exact: true })).toBeVisible();
  await expect(report.getByRole("heading", { name: "What to verify" })).toBeVisible();
  await expect(report.getByRole("heading", { name: "What this check can’t tell you" })).toBeVisible();
  expect(requests.filter((url) => new URL(url).origin !== new URL(page.url()).origin)).toEqual([]);

  await page.getByRole("link", { name: "Back to scanners" }).click();
  await expect(page).toHaveURL(/\/#scanners$/);
  await expect(page.getByRole("region", { name: "What do you want to check?" })).toBeFocused();
});

test("the scanner validates input and a result from the previous address is cleared on edit", async ({ page }) => {
  await page.goto("/scan/url");
  const input = page.getByRole("textbox", { name: "Web address" });
  const submit = page.getByRole("button", { name: "Check address" });
  await submit.click();
  await expect(page.getByRole("alert")).toHaveText("Enter a web address to check.");
  await expect(input).toBeFocused();
  await expect(input).toHaveAttribute("aria-invalid", "true");

  await input.fill("https://example.com:65536");
  await submit.click();
  await expect(page.getByRole("alert")).toHaveText("Enter a valid HTTP or HTTPS address, such as example.com.");

  await input.fill("example.com");
  await submit.click();
  await expect(page.getByText("Inconclusive", { exact: true })).toBeVisible();
  await expect(page.getByText("No common warning signs were found in the address. Its safety is still unknown.")).toBeVisible();
  await input.fill("example.org");
  await expect(page.getByText("Inconclusive", { exact: true })).toHaveCount(0);
  await expect(page.getByRole("alert")).toHaveCount(0);
});

test("an in-flight scan prevents duplicate submissions and the form recovers after a failed request", async ({ page }) => {
  await page.goto("/scan/url");
  let releaseRequest = () => {};
  const pending = new Promise<void>((resolve) => { releaseRequest = resolve; });
  await page.route(endpoint, async (route) => {
    await pending;
    await route.abort("connectionfailed");
  }, { times: 1 });

  const input = page.getByRole("textbox", { name: "Web address" });
  const submit = page.getByRole("button", { name: "Check address" });
  await input.fill("example.com");
  await submit.click();
  try {
    await expect(page.getByRole("status")).toHaveText("Checking the address…");
    await expect(submit).toBeDisabled();
    await expect(input).not.toBeEditable();
  } finally {
    releaseRequest();
  }
  await expect(page.getByRole("alert")).toHaveText("The URL scanner is temporarily unavailable. Try again in a moment.");
  await expect(input).toHaveValue("example.com");
  await expect(submit).toBeEnabled();

  await submit.click();
  await expect(page.getByText("Inconclusive", { exact: true })).toBeVisible();
});

test("the mobile scanner translates existing evidence without resubmitting the address", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 750 });
  await page.emulateMedia({ colorScheme: "dark" });
  let scans = 0;
  page.on("request", (request) => {
    if (request.url().endsWith("/api/v1/analyze/url")) scans++;
  });
  await page.goto("/scan/url");
  await page.getByRole("textbox", { name: "Web address" }).fill("https://bücher.example/");
  await page.getByRole("button", { name: "Check address" }).click();
  await expect(page.getByText("Internationalized hostname", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: /EN — Read in Hindi/ }).click();
  await expect(page.getByRole("heading", { name: "लिंक की जाँच", level: 1 })).toBeVisible();
  await expect(page.getByText("अंतरराष्ट्रीय होस्ट नाम", { exact: true })).toBeVisible();
  await page.evaluate(() => document.fonts.ready);
  await expect(page.locator("html")).toHaveJSProperty("scrollWidth", 320);
  await expect(page.locator("body")).toHaveCSS("background-color", "rgb(16, 23, 28)");
  expect(scans).toBe(1);
  await page.reload();
  await expect(page.getByRole("textbox", { name: "वेब पता" })).toHaveValue("");
  await expect(page.getByRole("heading", { name: "लिंक की जाँच", level: 1 })).toBeVisible();
});
