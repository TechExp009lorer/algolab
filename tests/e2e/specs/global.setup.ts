/**
 * Registers one user per test run and stores its authenticated browser state, so the suite stays
 * well under the API's registration rate limit (20 per hour per IP by default).
 */
import { test as setup } from "@playwright/test";

import { register } from "./helpers";

export const AUTH_FILE = "playwright/.auth/user.json";

setup("register the shared E2E user", async ({ page }) => {
  await register(page, "e2e-shared");
  await page.context().storageState({ path: AUTH_FILE });
});
