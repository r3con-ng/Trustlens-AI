import { expect, test } from "@playwright/test";

test("the dashboard opens Email Check and a Hindi .eml report does not show private fields", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Dashboard", exact: true }).click();
  await expect(page.getByRole("heading", { name: "URLhaus snapshot" })).toBeVisible();
  await page.getByRole("link", { name: "Email Check", exact: true }).click();
  const form = page.getByRole("region", { name: "Add an email" });
  const source = "From: reporter@mailer.example\nSubject: Private subject\nContent-Type: text/plain; charset=utf-8\n\nओटीपी हमें तुरंत भेजें।";
  await form.getByLabel("Read a UTF-8 .eml file").setInputFiles({
    name: "message.eml", mimeType: "message/rfc822", buffer: Buffer.from(source),
  });
  await expect(form.getByLabel("Email text or source")).toHaveValue(source);
  await form.getByRole("button", { name: "Check email" }).click();
  const report = page.locator(".scan-report");
  await expect(report.getByText("Suspicious email", { exact: true })).toBeVisible();
  await expect(report.getByText("mailer.example", { exact: true })).toBeVisible();
  await expect(report).not.toContainText(/reporter@|Private subject/);
  await page.getByRole("button", { name: /EN — Read in Hindi/ }).click();
  await expect(report.getByText("संदिग्ध ईमेल", { exact: true })).toBeVisible();
});

test("QR Check decodes the image locally and submits only reviewed text", async ({ page }) => {
  const payload = "https://example.test/preview?token=private-qr";
  // PNG of the reserved URL above, generated with qrencode -t PNG -s 4 -m 4.
  const png = "iVBORw0KGgoAAAANSUhEUgAAAJQAAACUAQMAAABP8pKXAAAABlBMVEUAAAD///+l2Z/dAAAAAnRSTlP//8i138cAAAAJcEhZcwAACxIAAAsSAdLdfvwAAAD/SURBVEiJ7ZVRDoMwDEN9A9//lr5BFyeANu1nw/2kVKI8UJvUTsH6bnjYPwwABS3NMGZ0F5Y4w5iBNKpHD7cwTsz7GNH3Lay6Ont+7MtdZmGO9qHbXeZWG8pe6M1Xd1nJA1X20PFJyCpoZy/2q5xVrJRg1SfqkB06y7ugDayUIVr4wwEh84PD7lfawfpSe4grZi7APh7UvoyZJn2oF1oxc95wnytm8Nm1IKndGTOO2mfF5KwmLo/3Plx5BGymZa921XTA0FOXf0SeHkqYy4Uaf1MbmIvax04tdsYcs1Lc9tTbfyZhtqUxsHLmPegatPKMWf+jlg/ZQSn7ag/7nb0AvUklPsBKRkEAAAAASUVORK5CYII=";
  const submissions: unknown[] = [];
  const destinationRequests: string[] = [];
  await page.route("https://example.test/**", (route) => {
    destinationRequests.push(route.request().url());
    return route.abort();
  });
  page.on("request", (request) => {
    if (request.url().endsWith("/api/v1/analyze/qr")) submissions.push(request.postDataJSON());
  });

  await page.setViewportSize({ width: 320, height: 740 });
  await page.goto("/scan/qr");
  const input = page.getByLabel("Decoded QR text");
  const file = page.getByLabel("Read a PNG, JPEG or WebP image");
  const submit = page.getByRole("button", { name: "Check QR" });
  await file.setInputFiles({ name: "corrupt.png", mimeType: "image/png", buffer: Buffer.from("invalid image") });
  await expect(page.getByRole("alert")).toContainText("Use a clear QR image");
  await expect(submit).toBeDisabled();
  await file.setInputFiles({ name: "qr.png", mimeType: "image/png", buffer: Buffer.from(png, "base64") });
  await expect(input).toHaveValue(payload);
  expect(submissions).toEqual([]);
  await submit.click();
  const report = page.locator(".scan-report");
  await expect(report.getByText("Inconclusive", { exact: true })).toBeVisible();
  await expect(report.getByText("example.test", { exact: true })).toBeVisible();
  await expect(report).not.toContainText("private-qr");
  await expect(report.getByRole("link")).toHaveCount(0);
  await expect(page.locator("html")).toHaveJSProperty("scrollWidth", 320);
  expect(submissions).toEqual([{ payload }]);
  expect(destinationRequests).toEqual([]);
  await expect(page).toHaveURL(/\/scan\/qr$/);
});
