import { defineConfig } from "@playwright/test";

const baseURL = "http://127.0.0.1:4173";
const apiOrigin = "http://127.0.0.1:4174";

export default defineConfig({
  testDir: "./tests",
  outputDir: "../.cache/e2e",
  use: {
    baseURL,
    launchOptions: { executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE },
    trace: "retain-on-failure",
  },
  webServer: [
    {
      command: "python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 4174 --no-access-log",
      cwd: "..",
      url: `${apiOrigin}/api/v1/health`,
    },
    {
      command: "npm run preview -- --host 127.0.0.1 --port 4173 --strictPort",
      env: { TRUSTLENS_API_ORIGIN: apiOrigin },
      url: baseURL,
    },
  ],
});
