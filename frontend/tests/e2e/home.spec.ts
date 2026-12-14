import { test, expect } from "@playwright/test";

test("la page d’accueil est accessible et identifiable", async ({ page }) => {
  await page.goto("/");
  await expect(page).toHaveTitle(/SYSGEC/);
  await expect(page.getByRole("heading", { name: "SYSGEC" })).toBeVisible();
});
