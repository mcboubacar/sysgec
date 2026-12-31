import { expect, test } from "@playwright/test";

const officeState = process.env.SYSGEC_MAIL_OFFICE_STATE;
const adminState = process.env.SYSGEC_ADMIN_STATE;
const origin = "http://localhost:3000";
const contactName = process.env.SYSGEC_DIRECTORY_TEST_CONTACT;
const followUpId = process.env.SYSGEC_DIRECTORY_TEST_FOLLOW_UP_ID;

test.use({ trace: "off", screenshot: "off", video: "off" });

test("le bureau du courrier gère le contact et consulte le suivi lié", async ({ browser }) => {
  test.skip(!officeState || !contactName || !followUpId || process.env.PLAYWRIGHT_BASE_URL !== origin,
    "Session Keycloak et jeu de contacts local requis");
  const context = await browser.newContext({ storageState: officeState });
  try {
    const page = await context.newPage();
    await page.goto(origin + "/api/auth/login?returnTo=%2Fcontacts");
    await expect(page.getByRole("heading", { name: "Contacts", exact: true })).toBeVisible({ timeout: 30_000 });
    await expect(page.getByRole("heading", { name: "Ajouter un contact" })).toBeVisible();
    await page.getByLabel("Rechercher par nom ou organisation").fill(contactName!);
    await page.getByRole("button", { name: "Rechercher" }).click();
    const row = page.getByRole("row", { name: new RegExp(contactName!) });
    await row.getByRole("link", { name: "Modifier" }).click();
    await expect(page.getByRole("heading", { name: "Modifier le contact" })).toBeVisible();
    await expect(page.getByLabel("Organisation", { exact: true })).toHaveValue("Organisme fictif de recette");
    await page.getByRole("button", { name: "Enregistrer" }).click();
    await expect(page.getByText("Contact enregistré.")).toBeVisible();

    await page.goto(origin + `/registre/${followUpId}`);
    const links = page.getByRole("region", { name: "Courriers liés" });
    await expect(links.getByRole("link", { name: "ARR-WF-0001" })).toBeVisible();
    await expect(links).toContainText("Suivi");
  } finally {
    await context.close();
  }
});

test("l'administrateur fonctionnel consulte les unités et gère les contacts", async ({ browser }) => {
  test.skip(!adminState || process.env.PLAYWRIGHT_BASE_URL !== origin,
    "Session temporaire Keycloak de l'administrateur fonctionnel requise");
  const context = await browser.newContext({ storageState: adminState });
  try {
    const page = await context.newPage();
    await page.goto(origin + "/api/auth/login?returnTo=%2Fadministration%2Fentites");
    await expect(page.getByRole("heading", { name: "Entités et périmètres" })).toBeVisible({ timeout: 30_000 });
    await expect(page.getByRole("heading", { name: "Créer une unité" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Unités administratives" })).toBeVisible();
    await page.goto(origin + "/contacts");
    await expect(page.getByRole("heading", { name: "Ajouter un contact" })).toBeVisible();
  } finally {
    await context.close();
  }
});
