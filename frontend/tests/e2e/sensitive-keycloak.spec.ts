import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import path from "node:path";
import { expect, test, type BrowserContext } from "@playwright/test";

const reportPath = process.env.SYSGEC_SENSITIVE_RECIPE_REPORT;
const pilotReportPath = process.env.SYSGEC_PILOT_REPORT;
const root = path.resolve(process.cwd(), "..");
const keycloak = "http://localhost:8080";

function dockerEnv(name: string): string {
  return execFileSync("docker", ["compose", "exec", "-T", "keycloak", "printenv", name], {
    cwd: root, encoding: "utf8",
  }).trim();
}

async function impersonate(context: BrowserContext, username: string) {
  if (dockerEnv("KC_HOSTNAME") !== keycloak) throw new Error("Keycloak local requis");
  const admin = await fetch(keycloak + "/realms/master/protocol/openid-connect/token", {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({
      grant_type: "password", client_id: "admin-cli",
      username: dockerEnv("KC_BOOTSTRAP_ADMIN_USERNAME"),
      password: dockerEnv("KC_BOOTSTRAP_ADMIN_PASSWORD"),
    }),
  });
  if (!admin.ok) throw new Error("Session administrative locale indisponible");
  const adminToken = (await admin.json()).access_token as string;
  const headers = { Authorization: "Bearer " + adminToken };
  const users = await fetch(keycloak + "/admin/realms/sysgec/users?" + new URLSearchParams({ username, exact: "true" }), { headers });
  if (!users.ok) throw new Error("Compte de recette indisponible");
  const [user] = await users.json() as Array<{ id: string; username: string }>;
  if (user?.username !== username) throw new Error("Compte de recette inattendu");
  const response = await fetch(keycloak + `/admin/realms/sysgec/users/${user.id}/impersonation`, {
    method: "POST", headers: { ...headers, "Content-Type": "application/json" }, body: "{}",
  });
  if (!response.ok) throw new Error("Impersonation locale indisponible");
  const cookies = response.headers.getSetCookie().map(header => {
    const pair = header.split(";", 1)[0];
    const separator = pair.indexOf("=");
    return { name: pair.slice(0, separator), value: pair.slice(separator + 1),
      domain: "localhost", path: "/realms/sysgec/", secure: false, httpOnly: true };
  });
  if (cookies.length < 2) throw new Error("Session Keycloak incomplète");
  await context.addCookies(cookies);
}

test.beforeEach(() => {
  test.skip(!reportPath || process.env.PLAYWRIGHT_BASE_URL !== "http://localhost:3000",
    "Recette Keycloak locale et rapport sensible requis");
});

test("recherche réelle par mot-clé et texte OCR sous Keycloak", async ({ page }) => {
  const report = JSON.parse(readFileSync(path.resolve(root, reportPath!), "utf8")) as {
    run: string;
    cases: Record<string, { incoming_id: string; reference: string; ocr_term: string }>;
  };
  const item = report.cases.RESTRICTED;
  await impersonate(page.context(), "test-officer");
  await page.goto("http://localhost:3000/api/auth/login?returnTo=" + encodeURIComponent(`/registre/${item.incoming_id}`));
  await expect(page.getByRole("heading", { name: item.reference })).toBeVisible({ timeout: 30000 });
  await page.goto("http://localhost:3000/recherche?" + new URLSearchParams({ keyword: `recette-${report.run}-restricted` }));
  await expect(page.getByRole("row", { name: new RegExp(item.reference) })).toBeVisible();
  await page.goto("http://localhost:3000/recherche?" + new URLSearchParams({ q: item.ocr_term, mode: "documents" }));
  await expect(page.getByRole("row", { name: new RegExp(item.reference) })).toBeVisible();
  await expect(page.getByText("Document ·", { exact: false })).toBeVisible();
});

test("un rôle sans habilitation ne voit pas la recherche sensible", async ({ page }) => {
  await impersonate(page.context(), "test-auditor");
  await page.goto("http://localhost:3000/api/auth/login?returnTo=%2Frecherche");
  await expect(page.getByRole("heading", { name: "Accès à la recherche refusé" })).toBeVisible({ timeout: 30000 });
});

test("le PDF signé du courrier sortant est consultable et téléchargeable", async ({ page }) => {
  const report = JSON.parse(readFileSync(path.resolve(root, reportPath!), "utf8")) as {
    cases: Record<string, { outgoing_id: string }>;
  };
  const id = report.cases.RESTRICTED.outgoing_id;
  await impersonate(page.context(), "test-officer");
  await page.goto("http://localhost:3000/api/auth/login?returnTo=%2Fsortant");
  expect(await page.getByRole("columnheader").allTextContents()).toEqual([
    "Référence", "Objet", "Contenu", "État", "Informations", "Numéro officiel",
  ]);
  const row = page.getByRole("row", { name: /Réponse de recette sensible/ });
  await expect(row.getByRole("link", { name: "Afficher le PDF" })).toBeVisible({ timeout: 30_000 });
  await row.getByRole("link", { name: "Plus d'infos" }).click();
  await expect(page).toHaveURL(new RegExp(`courrier=${id}`));
  const preview = page.getByRole("link", { name: "Afficher le PDF signé" });
  await expect(preview).toBeVisible({ timeout: 30_000 });
  const url = new URL((await preview.getAttribute("href"))!, "http://localhost:3000").toString();
  const shown = await page.context().request.get(url);
  expect(shown.status()).toBe(200);
  expect((await shown.body()).subarray(0, 4).toString()).toBe("%PDF");
  const downloaded = await page.context().request.get(url + "?download=1");
  expect(downloaded.status()).toBe(200);
  expect(downloaded.headers()["content-disposition"]).toContain("attachment");
  const textUrl = `http://localhost:3000/api/courriers-sortants/${encodeURIComponent(id)}/texte`;
  const text = await page.context().request.get(textUrl);
  expect(text.status()).toBe(200);
  expect(text.headers()["content-type"]).toContain("text/plain");
  const savedText = await page.context().request.get(textUrl + "?download=1");
  expect(savedText.headers()["content-disposition"]).toContain("attachment");
});

test("le début d’un mot retrouve le texte OCR sans élargir le périmètre", async ({ page }) => {
  test.skip(!pilotReportPath, "Jeu documentaire pilote requis");
  const report = JSON.parse(readFileSync(path.resolve(root, pilotReportPath!), "utf8")) as {
    cases: Record<string, { official_reference: string }>;
  };
  const reference = report.cases["PIL-RECH-A-21"].official_reference;
  await impersonate(page.context(), "test-officer");
  await page.goto("http://localhost:3000/api/auth/login?returnTo=" +
    encodeURIComponent("/recherche?q=observat&mode=documents"));
  await expect(page.getByRole("row", { name: new RegExp(reference) })).toBeVisible({ timeout: 30_000 });
  await expect(page.getByText("Document ·", { exact: false })).toBeVisible();
  await page.goto("http://localhost:3000/recherche?q=observat");
  await expect(page.getByRole("row", { name: new RegExp(reference) })).toBeVisible();
  await page.goto("http://localhost:3000/recherche?q=observat&mode=metadata");
  await expect(page.getByRole("heading", { name: "Aucun résultat" })).toBeVisible();
  await page.goto("http://localhost:3000/recherche?q=servat&mode=documents");
  await expect(page.getByRole("heading", { name: "Aucun résultat" })).toBeVisible();
});
