import { expect, test } from "@playwright/test";

test("the landing page introduces each scanner and supports keyboard navigation", async ({ page }) => {
  await page.goto("/");

  const skipLink = page.getByRole("link", { name: "Skip to content" });
  await page.keyboard.press("Tab");
  await expect(skipLink).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("main")).toBeFocused();

  await expect(page.getByRole("heading", { level: 1, name: "Pause. Check. Then decide." })).toBeVisible();
  const flow = page.getByRole("figure");
  for (const stage of ["Input sources", "TrustLens AI", "Safety result"]) {
    await expect(flow.getByText(stage, { exact: true })).toBeVisible();
  }

  const header = page.getByRole("banner");
  const initialHeaderTop = await header.evaluate((element) => element.getBoundingClientRect().top);
  await page.getByRole("link", { name: "Explore the scanners" }).click();
  await expect(page).toHaveURL(/#scanners$/);
  for (const name of ["URL check", "Message check", "Call transcript", "Email check", "QR check"]) {
    await expect(page.getByRole("region", { name, exact: true })).toBeVisible();
  }

  await page.getByRole("link", { name: "How it works" }).click();
  await expect(page).toHaveURL(/#how-it-works$/);
  await expect(page.getByRole("heading", { name: "See what raised the flag." })).toBeVisible();
  expect(await header.evaluate((element) => element.getBoundingClientRect().top)).toBe(initialHeaderTop);
  const backToTop = page.getByRole("link", { name: "Back to top" });
  await backToTop.click();
  await expect.poll(() => page.evaluate(() => window.scrollY)).toBe(0);
});

test("the mobile dropdown is keyboard accessible and leaves space above the destination", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 850 });
  await page.goto("/");

  const toggle = page.getByRole("button", { name: "Open navigation" });
  const nav = page.getByRole("navigation", { name: "Main navigation" });
  await expect(nav).toBeHidden();
  await toggle.press("Enter");
  await expect(nav.getByRole("link", { name: "Scanners" })).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(nav).toBeHidden();
  await expect(toggle).toBeFocused();

  await toggle.click();
  await nav.getByRole("link", { name: "How it works" }).click();
  await expect(page).toHaveURL(/#how-it-works$/);
  await expect(nav).toBeHidden();
  await expect(toggle).toHaveAttribute("aria-expanded", "false");
  const headerBottom = await page.getByRole("banner").evaluate((element) => element.getBoundingClientRect().bottom);
  const section = page.getByRole("region", { name: "See what raised the flag." });
  await expect.poll(() => section.evaluate((element) => element.getBoundingClientRect().top)).toBeGreaterThan(headerBottom);
});

test("the theme follows the device until a manual light or dark choice is saved", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "dark" });
  await page.goto("/");

  const body = page.locator("body");
  const switchToLight = page.getByRole("button", { name: "Switch to light mode" });
  const switchToDark = page.getByRole("button", { name: "Switch to dark mode" });
  const lightBackground = "rgb(255, 255, 255)";
  const darkBackground = "rgb(16, 23, 28)";
  await expect(body).toHaveCSS("background-color", darkBackground);
  await expect(switchToLight.locator("svg")).toHaveClass(/lucide-moon/);

  await page.emulateMedia({ colorScheme: "light" });
  await expect(body).toHaveCSS("background-color", lightBackground);
  await expect(switchToDark.locator("svg")).toHaveClass(/lucide-sun/);

  await switchToDark.click();
  await expect(body).toHaveCSS("background-color", darkBackground);
  await page.reload();
  await expect(body).toHaveCSS("background-color", darkBackground);

  await page.emulateMedia({ colorScheme: "dark" });
  await switchToLight.click();
  await expect(body).toHaveCSS("background-color", lightBackground);
  await page.reload();
  await expect(body).toHaveCSS("background-color", lightBackground);
});

test("theme switching still works for the visit when storage is blocked", async ({ page }) => {
  await page.addInitScript(() => {
    Object.defineProperty(window, "localStorage", {
      get() { throw new DOMException("Storage is blocked", "SecurityError"); },
    });
  });
  await page.emulateMedia({ colorScheme: "light" });
  await page.goto("/");

  await page.getByRole("button", { name: "Switch to dark mode" }).click();
  await expect(page.locator("body")).toHaveCSS("background-color", "rgb(16, 23, 28)");
  await expect(page.getByRole("button", { name: "Switch to light mode" })).toBeVisible();
});

test("English and Hindi both fit a narrow screen and the selected language survives reload", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 750 });
  await page.goto("/");

  const root = page.locator("html");
  await expect(root).toHaveAttribute("lang", "en");
  await page.evaluate(() => document.fonts.ready);
  await expect(root).toHaveJSProperty("scrollWidth", 320);

  const englishControl = page.getByRole("button", { name: /EN — Read in Hindi/ });
  await expect(englishControl.locator("svg")).toHaveClass(/lucide-languages/);
  await englishControl.click();
  await expect(root).toHaveAttribute("lang", "hi");
  await expect(page.getByRole("heading", { level: 1, name: "रुकें। जाँचें। फिर तय करें।" })).toBeVisible();
  await page.evaluate(() => document.fonts.ready);
  await expect(root).toHaveJSProperty("scrollWidth", 320);
  await page.reload();
  await expect(root).toHaveAttribute("lang", "hi");
  await page.getByRole("button", { name: /HI — अंग्रेज़ी में पढ़ें/ }).click();
  await expect(root).toHaveAttribute("lang", "en");
});

test("the typewriter completes without moving the hero and the flow animates", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "no-preference" });
  const startTime = new Date("2026-12-01T10:00:00Z");
  await page.clock.install({ time: startTime });
  await page.clock.pauseAt(new Date(startTime.getTime() + 1000));
  await Promise.all([
    page.waitForResponse((response) => response.ok() && response.url().includes("/assets/flowAnimation-")),
    page.goto("/"),
  ]);

  const headline = page.getByRole("heading", { level: 1, name: "Pause. Check. Then decide." });
  const lines = headline.locator(".tagline__typed");
  await expect(lines).toHaveText(["", ""]);
  await page.evaluate(() => document.fonts.ready);
  const height = await headline.evaluate((element) => element.getBoundingClientRect().height);
  const signals = page.locator(".flow-connector__signal");
  await expect(signals).toHaveCount(4);
  await expect(signals.last()).toHaveCSS("opacity", "0");

  await page.clock.runFor(400);
  await expect(lines.first()).toHaveText(/^Pa/);
  await page.clock.runFor(2200);
  await expect(lines).toHaveText(["Pause. Check.", "Then decide."]);
  await expect(signals.last()).toHaveCSS("opacity", "0.65");
  expect(await headline.evaluate((element) => element.getBoundingClientRect().height)).toBe(height);
});

test("reduced motion displays the whole tagline and a static safety flow immediately", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");

  await expect(page.locator(".tagline__typed")).toHaveText(["Pause. Check.", "Then decide."]);
  await expect(page.locator(".flow-connector__signal")).toHaveCount(0);
  await expect(page.getByRole("figure").getByText("Safety result", { exact: true })).toBeVisible();
});
