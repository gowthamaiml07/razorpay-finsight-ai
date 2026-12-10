import { defineConfig, devices } from "@playwright/test";
import { BROWSER_REQUEST_HEADERS, OWNER_STATE_FILE } from "./auth/phase16-auth";

export default defineConfig({
  testDir: "./e2e",
  globalSetup: "./auth/global-setup.ts",
  timeout: 60_000,
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [["list"]],
  use: {
    baseURL: "http://localhost:3000",
    storageState: OWNER_STATE_FILE,
    extraHTTPHeaders: { ...BROWSER_REQUEST_HEADERS },
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [
    {
      name: "desktop",
      use: {
        ...devices["Desktop Chrome"],
        viewport: { width: 1440, height: 900 },
      },
    },
    {
      name: "mobile",
      use: {
        ...devices["Pixel 7"],
        viewport: { width: 390, height: 844 },
      },
    },
  ],
});
