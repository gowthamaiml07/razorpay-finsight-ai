import { request, type FullConfig } from "@playwright/test";
import { ensureAuthFixtures, prepareScreenshotDirectory, waitForBackend } from "./phase16-auth";

export default async function globalSetup(_config: FullConfig): Promise<void> {
  prepareScreenshotDirectory();
  await waitForBackend(request);
  await ensureAuthFixtures(request);
}
