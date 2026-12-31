import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";

const credentialsPath = process.env.SYSGEC_PILOT_CREDENTIALS;
const origin = "http://localhost:3000";
const contactName = process.env.SYSGEC_DIRECTORY_TEST_CONTACT;

test.use({ trace: "off", screenshot: "off", video: "off" });

test("un agent réutilise un contact partagé sans gérer le répertoire ni les unités", async ({ page }) => {
  test.skip(!credentialsPath || !contactName || process.env.PLAYWRIGHT_BASE_URL !== origin,
    "Comptes pilotes et pile Keycloak locale requis");
  const credentials = readFileSync(credentialsPath!, "utf8");
  const line = credentials.split("\n").find((value) => value.startsWith("pilot-a-low: "));
  if (!line) throw new Error("Compte pilote-a-low absent du fichier privé");
  const password = line.slice("pilot-a-low: ".length);

  await page.goto(origin + "/api/auth/login?returnTo=%2Fcontacts");
  await page.locator("#username").fill("pilot-a-low");
  await page.locator("#password").fill(password);
  await page.locator("#kc-login").click();
  await expect(page.getByRole("heading", { name: "Contacts", exact: true })).toBeVisible({ timeout: 30_000 });

  await page.getByLabel("Rechercher par nom ou organisation").fill(contactName!);
  await page.getByRole("button", { name: "Rechercher" }).click();
  const row = page.getByRole("row", { name: new RegExp(contactName!) });
  await expect(row).toBeVisible();
  await expect(page.getByRole("heading", { name: "Ajouter un contact" })).toHaveCount(0);
  await row.getByRole("link", { name: "Destinataire" }).click();
  await expect(page.getByLabel("Destinataire", { exact: true })).toHaveValue(contactName!);
  await expect(page.getByLabel("Organisation", { exact: true })).toHaveValue("Organisme fictif de recette");

  await page.goto(origin + "/administration/entites");
  await expect(page.getByRole("heading", { name: "Accès refusé" })).toBeVisible();
});
