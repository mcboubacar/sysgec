import { expect, test, type Page } from "@playwright/test";

const password = process.env.PLAYWRIGHT_DEMO_PASSWORD;
test.use({ trace: "off" });

async function login(page: Page, username: string) {
  await page.goto("/connexion");
  await page.getByRole("link", { name: "Se connecter" }).click();
  await page.locator("#username").fill(username);
  await page.locator("#password").fill(password!);
  await page.locator("#kc-login").click();
  await expect(page.locator(".nav-count")).toBeVisible({ timeout: 30000 });
}

test.beforeEach(async ({ baseURL }) => {
  test.skip(!password, "Mot de passe des comptes de démonstration requis");
  test.skip(!baseURL || !["localhost", "127.0.0.1"].includes(new URL(baseURL).hostname),
    "Recette réservée à la démonstration locale");
  test.setTimeout(120000);
});

for (const username of ["test-archive", "test-system", "test-approver", "test-signatory"]) {
  test(`${username} ne peut pas ouvrir directement le formulaire de départ`, async ({ page }) => {
    await login(page, username);
    await expect(page.locator('a[href="/sortant/nouveau"]')).toHaveCount(0);
    for (const path of ["/sortant/nouveau", "/sortant/nouveau?repondre_a=00000000-0000-4000-8000-000000000001"]) {
      await page.goto(path);
      await expect(page.getByRole("heading", { name: "Accès refusé" })).toBeVisible();
      await expect(page.locator("form")).toHaveCount(0);
    }
  });
}

test("test-manager peut initier un départ", async ({ page }) => {
  await login(page, "test-manager");
  await page.locator('a[href="/sortant/nouveau"]').first().click();
  await expect(page.getByRole("button", { name: "Créer le projet" })).toBeVisible();
});

test("test-system consulte les dix profils et ouvre la gestion des utilisateurs", async ({ page }) => {
  await login(page, "test-system");
  await page.goto("/administration/utilisateurs");
  const profiles = page.locator("tbody tr");
  await expect(profiles).toHaveCount(10);
  for (const [name, role] of [
    ["test-manager", "UNIT_MANAGER"], ["test-archive", "ARCHIVE_READER"], ["test-system", "SYSTEM_ADMIN"],
  ]) {
    await expect(profiles.filter({ hasText: name })).toContainText(role);
  }
  const [admin] = await Promise.all([
    page.waitForEvent("popup"),
    page.getByRole("link", { name: /Ouvrir la gestion des utilisateurs dans Keycloak/ }).click(),
  ]);
  await admin.getByText(/^(Add|Create) user$/i).click({ timeout: 30000 });
  await expect(admin.locator('input[name="username"]')).toBeVisible();
  await expect(admin.getByLabel(/Code unité SYSGEC/)).toBeEditable();
  await expect(admin.getByText(/Forbidden|No realm access/i)).toHaveCount(0);
  await page.goto("/administration/audit");
  await expect(page.getByRole("heading", { name: "Accès refusé" })).toBeVisible();
});

test("la création de départ demande une session", async ({ page }) => {
  await page.goto("/sortant/nouveau");
  await expect(page.getByRole("link", { name: "Se connecter" })).toBeVisible();
  await expect(page.locator("form")).toHaveCount(0);
});

for (const username of ["test-manager", "test-system", "test-archive"]) {
  test(`consultation des archives par ${username}`, async ({ page }) => {
    await login(page, username);
    await page.goto("/archives");
    const heading = username === "test-archive" ? /Aucune archive|dossiers archivés/ : /Accès aux archives refusé/;
    await expect(page.getByRole("heading", { name: heading })).toBeVisible();
    await expect(page.locator('input[type="file"]')).toHaveCount(0);
  });
}

for (const username of [
  "test-manager", "test-officer", "test-mail-office", "test-routing", "test-approver",
  "test-signatory", "test-archive", "test-system", "test-admin", "test-auditor",
]) {
  test(`enregistrement direct des arrivées par ${username}`, async ({ page }) => {
    await login(page, username);
    await page.goto("/registre/nouveau");
    if (username === "test-mail-office") {
      await expect(page.locator('form input[name="subject"]')).toBeVisible();
    } else {
      await expect(page.getByRole("heading", { name: "Accès refusé" })).toBeVisible();
      await expect(page.locator("form")).toHaveCount(0);
    }
  });
}
