import { readFileSync } from "node:fs";
import { expect, test, type Page } from "@playwright/test";

const credentialPath = process.env.SYSGEC_PILOT_CREDENTIALS;
const pilotReportPath = process.env.SYSGEC_PILOT_REPORT;
const origin = "http://localhost:3000";

function passwordFor(name: string): string {
  const credentials = readFileSync(credentialPath!, "utf8");
  const line = credentials.split("\n").find((item) => item.startsWith(name + ": "));
  if (!line) throw new Error(`Compte pilote absent : ${name}`);
  return line.slice(name.length + 2);
}

async function signIn(page: Page, name: string) {
  await page.goto(origin + "/api/auth/login?returnTo=%2Frecherche");
  await page.locator("#username").fill(name);
  await page.locator("#password").fill(passwordFor(name));
  await page.locator("#kc-login").click();
  await expect(page.getByRole("heading", { name: "Rechercher un courrier" })).toBeVisible({ timeout: 30_000 });
}

test.beforeEach(() => {
  test.skip(!credentialPath || process.env.PLAYWRIGHT_BASE_URL !== origin,
    "Identifiants pilotes et instance locale requis");
});

test("A_LOW voit son mot-clé sans voir le courrier confidentiel", async ({ page }) => {
  await signIn(page, "pilot-a-low");
  await page.goto(origin + "/recherche?keyword=collection-restreinte");
  await expect(page.getByRole("row", { name: /Note fictive sur les collections/ })).toBeVisible();
  await expect(page.locator('select[name="confidentiality"] option')).toHaveText([
    "Tous les niveaux", "Normale", "Restreinte", "Confidentielle", "Hautement confidentielle",
  ]);
  await page.goto(origin + "/recherche?keyword=contrat-confidentiel");
  await expect(page.getByRole("heading", { name: "Aucun résultat" })).toBeVisible();
});

test("B_HIGH retrouve son texte OCR sans voir l'unité A", async ({ page }) => {
  await signIn(page, "pilot-b-high");
  await page.goto(origin + "/recherche?q=spectrometres&mode=documents");
  await expect(page.getByRole("row", { name: /Inventaire des laboratoires/ })).toBeVisible();
  await expect(page.getByText("Document ·", { exact: false })).toBeVisible();
  await page.goto(origin + "/recherche?external_reference=PIL-RECH-A-07");
  await expect(page.getByRole("heading", { name: "Aucun résultat" })).toBeVisible();
  await page.goto(origin + "/recherche?q=observat&mode=documents");
  await expect(page.getByRole("heading", { name: "Aucun résultat" })).toBeVisible();
});

test("le scan entrant s’affiche, se télécharge et reste interdit à l’autre unité", async ({ page, browser }) => {
  test.skip(!pilotReportPath, "Rapport du jeu pilote local requis");
  const report = JSON.parse(readFileSync(pilotReportPath!, "utf8")) as {
    cases: Record<string, { id: string }>;
  };
  await signIn(page, "pilot-a-low");
  await page.goto(origin + "/registre");
  expect(await page.getByRole("columnheader").allTextContents()).toEqual([
    "Référence", "Objet", "Contenu", "Réception", "Priorité", "État", "Informations",
  ]);
  const row = page.getByRole("row", { name: /ARR-2026-000029/ });
  await expect(row.getByRole("link", { name: "Afficher le PDF" })).toBeVisible();
  await expect(row.getByRole("link", { name: "ARR-2026-000029" })).toHaveCount(0);
  await row.getByRole("link", { name: "Plus d'infos" }).click();
  await expect(page).toHaveURL(new RegExp(`/registre/${report.cases["PIL-CONF-A-R01"].id}$`));
  const history = page.getByRole("region", { name: "Chronologie du courrier" });
  await expect(history).toContainText("Affectation du courrier");
  await expect(history).toContainText("Destination : Direction administrative et financière (DAF)");
  await expect(history).not.toContainText("De Enregistré à À ventiler");
  await expect(history).not.toContainText("KEYWORDS_UPDATED");
  await expect(history).not.toContainText("Dépôt du scan du courrier arrivé");
  const preview = page.getByRole("link", { name: "Afficher le scan PDF" });
  await expect(preview).toBeVisible();
  const url = new URL((await preview.getAttribute("href"))!, origin).toString();
  const shown = await page.context().request.get(url);
  expect(shown.status()).toBe(200);
  expect(shown.headers()["content-type"]).toContain("application/pdf");
  expect((await shown.body()).subarray(0, 4).toString()).toBe("%PDF");
  const downloaded = await page.context().request.get(url + "?download=1");
  expect(downloaded.status()).toBe(200);
  expect(downloaded.headers()["content-disposition"]).toContain("attachment");

  const otherContext = await browser.newContext();
  try {
    const otherPage = await otherContext.newPage();
    await signIn(otherPage, "pilot-b-high");
    expect((await otherContext.request.get(url)).status()).toBe(403);
  } finally {
    await otherContext.close();
  }
});
