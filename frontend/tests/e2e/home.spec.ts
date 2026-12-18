import { test, expect } from "@playwright/test";

test("la page d’accueil redirige vers la connexion sans session", async ({ page }) => {
  await page.goto("/");
  await expect(page).toHaveTitle(/SYSGEC/);
  await expect(page).toHaveURL(/\/connexion$/);
  await expect(page.getByRole("heading", { name: "Connexion à SYSGEC" })).toBeVisible();
});

test("le registre protège l’accès sans session OIDC", async ({ page }) => {
  await page.goto("/registre");
  await expect(page.getByRole("heading", { name: "Courrier entrant" })).toBeVisible();
  await expect(page.getByText("Connectez-vous pour ouvrir le registre")).toBeVisible();
});

test("la page de connexion propose le démarrage OIDC", async ({ page }) => {
  await page.goto("/connexion");
  await expect(page.getByRole("link", { name: "Se connecter" })).toHaveAttribute("href", "/api/auth/login?returnTo=/");
});
