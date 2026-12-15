import { test, expect } from "@playwright/test";

test("la page d’accueil est accessible et identifiable", async ({ page }) => {
  await page.goto("/");
  await expect(page).toHaveTitle(/SYSGEC/);
  await expect(page.getByRole("heading", { name: "Bonjour, Admin" })).toBeVisible();
  await expect(page.getByText("SYSGEC", { exact: true })).toBeVisible();
});

test("le registre protège l’accès sans session OIDC", async ({ page }) => {
  await page.goto("/registre");
  await expect(page.getByRole("heading", { name: "Registre entrant" })).toBeVisible();
  await expect(page.getByText("Connectez-vous pour ouvrir le registre")).toBeVisible();
});

test("le démarrage OIDC échoue proprement sans configuration", async ({ page }) => {
  const response = await page.request.get("/api/auth/login");
  expect(response.status()).toBe(503);
});
