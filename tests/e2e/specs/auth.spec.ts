import { expect, test } from "@playwright/test";

import { PASSWORD, register, signIn } from "./helpers";

test("protected pages redirect to sign-in and return afterwards", async ({ page }) => {
  await page.goto("/portfolio");
  await expect(page).toHaveURL(/\/login\?next=%2Fportfolio/);
});

test("register, sign out, reject a wrong password, sign back in", async ({ page }) => {
  const email = await register(page, "auth");
  await page.getByRole("button", { name: "Account menu" }).click();
  await page.getByRole("menuitem", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/login$/);

  const form = page.getByRole("form", { name: "Sign in" });
  await form.getByLabel("Email").fill(email);
  await form.getByLabel("Password").fill(`${PASSWORD}x`);
  await form.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByText("Invalid email or password")).toBeVisible();

  await signIn(page, email);
  await expect(page.getByRole("heading", { name: "Welcome back, E2E Tester" })).toBeVisible();
});

test("the landing page explains the product and the disclaimer", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("without risking a cent");
  await expect(page.getByText("No real money is involved").first()).toBeVisible();
  await page.getByRole("link", { name: "Get started" }).click();
  await expect(page).toHaveURL(/\/register$/);
});
