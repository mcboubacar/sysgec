import { randomUUID } from "node:crypto";
import { expect, test, type Locator, type Page } from "@playwright/test";

// Ces tests créent des courriers de recette et ne doivent jamais viser le domaine de démonstration.
test.use({ trace: "off", video: "off", screenshot: "off", actionTimeout: 20_000 });
const password = process.env.PLAYWRIGHT_DEMO_PASSWORD;
const issuer = process.env.SYSGEC_OIDC_ISSUER;
const incomingId = process.env.PLAYWRIGHT_SESSION_INCOMING_ID;
const ttl = Number(process.env.PLAYWRIGHT_SESSION_EXPIRY_SECONDS);
const officer = "test-officer";

test.beforeEach(async ({ baseURL }) => {
  test.skip(process.env.PLAYWRIGHT_SESSION_TEST !== "1", "Pile locale jetable requise");
  test.setTimeout(120_000);
  if (!baseURL || !issuer || !password
    || ![new URL(baseURL), new URL(issuer)].every(url => ["localhost", "127.0.0.1"].includes(url.hostname))
    || !/^\/realms\/sysgec-cycle(?:-[a-z0-9-]+)?$/.test(new URL(issuer).pathname)) {
    throw new Error("Ce parcours nécessite le domaine temporaire local sysgec-cycle et ses profils.");
  }
});

async function authenticate(page: Page, username: string) {
  await page.locator("#username").waitFor();
  const login = new URL(page.url());
  expect(login.origin).toBe(new URL(issuer!).origin);
  expect(login.pathname.startsWith(new URL(issuer!).pathname + "/")).toBe(true);
  await page.locator("#username").fill(username);
  try {
    await page.locator("#password").fill(password!);
  } catch {
    throw new Error("Saisie du mot de passe de recette impossible.");
  }
  await page.locator("#kc-login").click();
}

async function openForm(page: Page, reply = false) {
  const path = reply ? `/sortant/nouveau?repondre_a=${incomingId}` : "/sortant/nouveau";
  await page.goto(`/api/auth/login?returnTo=${encodeURIComponent(path)}`);
  await authenticate(page, officer);
  await expect(page.getByLabel("Projet de courrier")).toBeVisible({ timeout: 25_000 });
  const fields = {
    subject: "Reprise " + randomUUID().slice(0, 8),
    letter_date: "2026-12-24T15:15",
    recipient_name: "Direction technique",
    recipient_organization: "Service de démonstration",
    recipient_email: "contact@example.test",
    summary: "Résumé de recette",
    draft_text: "Première ligne du projet\n\nDeuxième paragraphe " + "é".repeat(400),
  };
  for (const [name, value] of Object.entries(fields)) {
    await page.locator(`[name="${name}"]`).fill(value);
  }
  for (const [name, value] of Object.entries(fields)) {
    await expect(page.locator(`[name="${name}"]`)).toHaveValue(value);
  }
  return fields;
}

async function checkRecovery(scope: Page | Locator) {
  const notice = scope.getByRole("region", { name: "Reconnexion" });
  await expect(notice.getByRole("alert")).toContainText("Votre session a expiré");
  await expect(notice.getByRole("alert").getByText(
    "Attention : ne fermez pas et n’actualisez pas l’onglet contenant votre saisie.",
    { exact: true },
  )).toBeVisible();
  await expect(notice).toContainText("Votre saisie reste dans cet onglet");
  await expect(scope.locator("textarea")).toHaveCount(0);
}

async function reconnect(page: Page, username = officer, sso = false) {
  const [other] = await Promise.all([
    page.waitForEvent("popup"),
    page.getByRole("link", { name: "Se reconnecter dans un autre onglet" }).click(),
  ]);
  try {
    if (!sso) await authenticate(other, username);
    await expect(other.getByRole("heading", { name: /Bonjour/ })).toBeVisible({ timeout: 25_000 });
  } finally {
    await other.close();
  }
  await page.getByRole("button", { name: "Vérifier ma session" }).click();
}

test("clôture avec réponse et archivage réservés au bureau du courrier", async ({ page, context }) => {
  const number = process.env.PLAYWRIGHT_CLOSING_REPLY;
  const reference = process.env.PLAYWRIGHT_TASKS_FIRST_REFERENCE;
  test.skip(!incomingId || !number?.startsWith("DEP-TEST-") || !reference?.startsWith("ARR-SESSION-"),
    "Arrivée fictive avec réponse expédiée requise");
  const path = `/registre/${incomingId}`;
  async function login(username: string) {
    await context.clearCookies();
    await page.goto("/api/auth/login?returnTo=/bannettes");
    await authenticate(page, username);
    await expect(page.getByRole("heading", { name: "Mes courriers à traiter" })).toBeVisible();
  }
  const task = page.getByRole("link", { name: reference, exact: true });
  const close = page.getByRole("button", { name: "Clôturer avec réponse" });
  await login(officer);
  await expect(task).toHaveCount(0);
  await page.goto(path);
  await expect(page.getByRole("heading", { name: reference, exact: true })).toBeVisible();
  await expect(page.getByText(number!, { exact: true })).toBeVisible();
  await expect(close).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Répondre", exact: true })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Rattacher la réponse" })).toHaveCount(0);
  await login("test-routing");
  await expect(task).toHaveCount(0);
  await page.goto(path);
  await expect(page.getByRole("heading", { name: reference, exact: true })).toBeVisible();
  await expect(close).toHaveCount(0);
  await login("test-mail-office");
  await expect(page.getByRole("row").filter({ has: task })).toContainText("Clôturer avec réponse");
  await task.click();
  await page.getByLabel("Réponse expédiée").selectOption({ label: number! });
  await close.click();
  await expect(page.getByText("Clôturé avec réponse", { exact: true }).first()).toBeVisible();
  await expect(close).toHaveCount(0);
  await login("test-routing");
  await expect(task).toHaveCount(0);
  await page.goto(path);
  await expect(page.getByText("Clôturé avec réponse", { exact: true }).first()).toBeVisible();
  await expect(page.getByRole("button", { name: "Archiver le courrier" })).toHaveCount(0);
  await login("test-mail-office");
  await expect(page.getByRole("row").filter({ has: task })).toContainText("Archiver");
  await task.click();
  await page.getByLabel("Règle de conservation").fill("Recette de clôture");
  await page.getByRole("button", { name: "Archiver le courrier" }).click();
  await expect(page.getByRole("link", { name: "Consulter les archives" })).toBeVisible();
  await page.goto("/bannettes");
  await expect(task).toHaveCount(0);
});

test("départ expédié, clôture puis passage des tâches aux archives", async ({ page, context }) => {
  const reference = process.env.PLAYWRIGHT_ARCHIVE_DEPARTURE;
  test.skip(!reference?.startsWith("DEP-TEST-"), "Départ fictif expédié requis");
  await page.goto("/api/auth/login?returnTo=/bannettes");
  await authenticate(page, "test-mail-office");
  await expect(page.getByRole("link", { name: "consultez les archives" })).toBeVisible();
  const task = page.getByRole("link", { name: reference, exact: true });
  await task.click();
  const back = page.getByRole("link", { name: /Mes courriers à traiter/ });
  const create = page.getByRole("link", { name: "Initier un courrier" });
  for (const width of [1280, 360]) {
    await page.setViewportSize({ width, height: 800 });
    await expect(back).toBeInViewport();
    await expect(create).toBeInViewport();
    const left = (await back.boundingBox())!;
    const right = (await create.boundingBox())!;
    expect(Math.max(right.x - left.x - left.width, right.y - left.y - left.height)).toBeGreaterThanOrEqual(12);
    expect(right.x + right.width).toBeLessThanOrEqual(width);
  }
  await page.getByRole("button", { name: "Clôturer le courrier" }).click();
  await expect(page.getByText(/Courrier départ clôturé/)).toBeVisible();
  await expect(page.getByRole("button", { name: "Archiver le courrier" })).toBeVisible();
  await back.click();
  await expect(page.getByRole("row").filter({ has: task })).toContainText("Archiver");
  await task.click();
  await page.getByLabel("Règle de conservation").fill("Conservation de recette");
  await page.getByRole("button", { name: "Archiver le courrier" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Courrier départ archivé" })).toBeVisible();
  await expect(task).toHaveCount(0);
  await page.getByRole("link", { name: "Voir le courrier dans les archives" }).click();
  await expect(page.locator("tr:target")).toContainText(reference!);
  await context.clearCookies();
  await page.goto("/api/auth/login?returnTo=/bannettes");
  await authenticate(page, officer);
  await expect(page.getByRole("heading", { name: "Mes courriers à traiter" })).toBeVisible();
  await expect(page.locator('a[href^="/archives"]')).toHaveCount(0);
});

test("expiration réelle du jeton pendant une réponse, puis reprise sans envoi automatique", async ({ page, context }) => {
  test.skip(!incomingId || !Number.isInteger(ttl) || ttl < 10 || ttl > 60, "Jeton court et entrant en traitement requis");
  const values = await openForm(page, true);
  const initial = page.url();
  const submit = page.getByRole("button", { name: "Créer le projet de réponse" });
  // Laisser expirer le jeton OIDC réel tout en conservant le cookie de session Next.js.
  await page.waitForTimeout((ttl + 1) * 1000);
  expect((await context.cookies()).some(c => c.name === "sysgec_session")).toBe(true);
  await submit.click();
  await checkRecovery(page);
  await expect(page).toHaveURL(initial);
  await reconnect(page, officer, true);
  for (const [name, value] of Object.entries(values)) {
    await expect(page.locator(`[name="${name}"]`)).toHaveValue(value);
  }
  await expect(page).toHaveURL(initial);
  await submit.click();
  await expect(page.getByText(/Projet de réponse créé et rattaché/)).toBeVisible({ timeout: 15_000 });
  await expect(page.locator("tbody tr")).toHaveCount(1);
  await expect(page.locator("td strong").first()).toHaveText(/^DEP-PROJET-/);
  await expect(page.getByLabel("Texte du projet")).toHaveValue(values.draft_text);
  await page.goto(`/registre/${incomingId}`);
  await expect(page.getByText("En attente de réponse", { exact: true })).toBeVisible();
});

test("cookie absent, autre compte refusé et reprise du départ spontané par l’auteur", async ({ page, context }) => {
  const fields = await openForm(page);
  const submit = page.getByRole("button", { name: "Créer le projet", exact: true });
  await context.clearCookies();
  await submit.click();
  await checkRecovery(page);
  await page.getByRole("button", { name: "Vérifier ma session" }).click();
  await checkRecovery(page);
  await reconnect(page, "test-manager");
  await expect(page.getByRole("region", { name: "Reconnexion" }).getByRole("alert"))
    .toContainText("Un autre compte est connecté");
  await expect(page.locator("textarea")).toHaveCount(0);
  await expect(submit).toHaveCount(0);
  await context.clearCookies();
  await reconnect(page);
  for (const [name, value] of Object.entries(fields)) {
    await expect(page.locator(`[name="${name}"]`)).toHaveValue(value);
  }
  await submit.click();
  await expect(page.getByRole("row").filter({ hasText: fields.subject })).toHaveCount(1);
});

test("autre compte déjà connecté lors de la création du projet", async ({ page, context }) => {
  const fields = await openForm(page);
  await context.clearCookies();
  const other = await context.newPage();
  await other.goto("/api/auth/login?returnTo=/");
  await authenticate(other, "test-manager");
  await expect(other.getByRole("heading", { name: /Bonjour/ })).toBeVisible();
  await other.close();
  await page.getByRole("button", { name: "Créer le projet", exact: true }).click();
  const notice = page.getByRole("region", { name: "Reconnexion" });
  await expect(notice.getByRole("alert")).toContainText("Un autre compte est connecté");
  await expect(page.locator("textarea")).toHaveCount(0);
  await context.clearCookies();
  await reconnect(page);
  await expect(page.getByLabel("Projet de courrier")).toHaveValue(fields.draft_text);
  await expect(page.getByLabel("Objet")).toHaveValue(fields.subject);
});

test("brouillon sans doublon, reprise de la version et lecture du texte après soumission", async ({ page, context }) => {
  const fields = await openForm(page);
  await page.getByRole("button", { name: "Créer le projet", exact: true }).click();
  const row = page.getByRole("row").filter({ hasText: fields.subject });
  await row.getByRole("link", { name: "Plus d'infos" }).click();
  const editor = row.getByLabel("Texte du projet");
  await expect(editor).toHaveValue(fields.draft_text);
  await expect(row.locator("details > p")).toHaveCount(0);
  const revision = fields.draft_text + "\nDernière modification.";
  await editor.fill(revision);
  await context.clearCookies();
  await row.getByRole("button", { name: "Enregistrer les modifications" }).click();
  await checkRecovery(row);
  await reconnect(page);
  await expect(editor).toHaveValue(revision);
  await row.getByRole("button", { name: "Enregistrer les modifications" }).click();
  await expect(row.getByLabel("Texte du projet · version 2")).toHaveValue(revision);
  await row.getByRole("button", { name: "Soumettre pour approbation" }).click();
  await expect(row.getByText("En attente d’approbation", { exact: true })).toBeVisible();
  await expect(editor).toHaveCount(0);
  const content = row.locator("details > p");
  await expect(content).toHaveCount(1);
  // Les formulaires multipart sérialisent les sauts de ligne en CRLF.
  expect((await content.textContent())?.replaceAll("\r\n", "\n")).toBe(revision);
  await expect(content).toHaveCSS("white-space", "pre-wrap");
  expect(await content.evaluate(el => el.scrollWidth <= el.clientWidth + 1)).toBe(true);
});
