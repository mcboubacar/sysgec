import { test, expect } from "@playwright/test";
import { statusLabel } from "../../lib/registry";
import { roleLabel } from "../../lib/roles";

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
  const href = await page.getByRole("link", { name: "Se connecter" }).getAttribute("href");
  const login = new URL(href!, page.url());
  expect(login.origin).toBe(new URL(page.url()).origin);
  expect(login.pathname).toBe("/api/auth/login");
  expect(login.searchParams.getAll("returnTo")).toEqual(["/"]);
});

test("la recherche protège le formulaire sans session", async ({ page }) => {
  await page.goto("/recherche");
  await expect(page.getByRole("heading", { name: "Rechercher un courrier" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Connectez-vous pour rechercher" })).toBeVisible();
  await expect(page.getByRole("search")).toHaveCount(0);
});

test("le titre de la bannette suit l’onglet sélectionné", async ({ page }) => {
  await page.goto("/bannettes");
  await expect(page.getByRole("heading", { level: 1, name: "Mes courriers à traiter" })).toBeVisible();
  await page.getByRole("link", { name: "Mes traitements effectués", exact: true }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Mes traitements effectués" })).toBeVisible();
});

test("les libellés distinguent la clôture de l’archivage et nomment le bureau du courrier", () => {
  expect(statusLabel("CLOSED", "ARCHIVED")).toBe(statusLabel("ARCHIVED"));
  expect(statusLabel("ARCHIVED")).toBe("Archivé");
  expect(statusLabel("CLOSED", "REOPENED")).toBe("Clôturé");
  expect(statusLabel("CLOSED")).toBe("Clôturé");
  expect(roleLabel("MAIL_OFFICE")).toBe("Bureau du courrier");
});
