import { expect, test } from "@playwright/test";

test("the methodology and privacy controls are accessible in both languages", async ({ page }) => {
  await page.goto("/dashboard");
  await page.getByRole("link", { name: "About these checks" }).click();
  await expect(page.getByRole("heading", { name: "What the scanners check" })).toBeVisible();
  await page.getByRole("link", { name: "Dashboard", exact: true }).first().click();
  await page.getByRole("link", { name: "Privacy settings" }).click();
  const saveReports = page.getByRole("checkbox", { name: "Save future reports in this browser’s history" });
  await expect(saveReports).not.toBeChecked();
  await expect(page.getByRole("checkbox", { name: "Use OpenRouter to prioritize findings" })).not.toBeChecked();
  await page.getByRole("button", { name: /EN — Read in Hindi/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: "गोपनीयता सेटिंग" })).toBeVisible();
  await expect(page.getByRole("checkbox", { name: "नई रिपोर्ट इस ब्राउज़र के इतिहास में सेव करें" })).not.toBeChecked();
});

test("opted-in reports can be reopened, reviewed and deleted from the same browser", async ({ page, browser }) => {
  test.skip(!process.env.TRUSTLENS_DATABASE_URL, "Set TRUSTLENS_DATABASE_URL to a migrated disposable PostgreSQL database");

  await page.goto("/settings");
  const saveReports = page.getByRole("checkbox", { name: "Save future reports in this browser’s history" });
  await expect(saveReports).toBeEnabled();
  await saveReports.check();
  await page.goto("/scan/url");
  await page.getByRole("textbox").fill("https://private-host.example/path?token=private-value");
  await page.getByRole("button", { name: "Check address" }).click();
  await expect(page.getByText("Saved to scan history.")).toBeVisible();
  await page.getByRole("link", { name: "View report" }).click();
  await expect(page.getByRole("heading", { name: "Was this report useful?" })).toBeVisible();
  await expect(page.getByRole("main")).not.toContainText(/private-host|private-value/);

  const otherBrowser = await browser.newContext();
  try {
    const visitor = await otherBrowser.newPage();
    await visitor.goto(page.url());
    await expect(visitor.getByText("This report is unavailable, expired, or belongs to a different browser.")).toBeVisible();
  } finally {
    await otherBrowser.close();
  }

  await page.route("**/api/v1/feedback", (route) => route.fulfill({
    status: 500,
    contentType: "application/json",
    body: JSON.stringify({ detail: { code: "service_unavailable" } }),
  }));
  await page.getByRole("button", { name: "Helpful", exact: true }).click();
  await expect(page.getByText("Couldn’t update this report. Try again.")).toBeVisible();
  await page.unroute("**/api/v1/feedback");

  await page.getByRole("button", { name: "Helpful", exact: true }).click();
  await expect(page.getByText("Feedback saved for review.")).toBeVisible();
  page.once("dialog", (dialog) => dialog.accept());
  await page.getByRole("button", { name: "Delete this report" }).click();
  await expect(page).toHaveURL(/\/history$/);
  await expect(page.getByText("There are no saved reports.")).toBeVisible();
});
