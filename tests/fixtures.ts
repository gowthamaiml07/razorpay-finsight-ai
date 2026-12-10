import { test as base, type APIRequestContext } from "@playwright/test";
import { authenticatedApiContext, loginWithApi } from "./auth/phase16-auth";

type Fixtures = {
  request: APIRequestContext;
};

type WorkerFixtures = {
  ownerApi: APIRequestContext;
};

export const test = base.extend<Fixtures, WorkerFixtures>({
  ownerApi: [
    async ({ playwright }, use) => {
      const login = await loginWithApi(playwright.request, "owner");
      const context = await authenticatedApiContext(playwright.request, login.storageState);
      try {
        await use(context);
      } finally {
        await context.dispose();
      }
    },
    { scope: "worker" },
  ],
  request: async ({ ownerApi }, use) => {
    await use(ownerApi);
  },
});

export { expect } from "@playwright/test";
