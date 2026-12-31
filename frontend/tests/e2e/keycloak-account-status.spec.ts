import { expect, test, type Page } from "@playwright/test";

async function signIn(page: Page, username: string, password: string, destination: string) {
  await page.goto(`/api/auth/login?returnTo=${encodeURIComponent(destination)}`);
  await page.locator("#username").fill(username);
  await page.locator("#password").fill(password);
  await page.getByRole("button", { name: /sign in|connexion/i }).click();
}

test("bloque les sessions ouvertes d’un compte désactivé et accepte une nouvelle session après réactivation", async ({ page, browser, baseURL }) => {
  const admin = process.env.PLAYWRIGHT_OIDC_CONSOLE_ADMIN_USERNAME;
  const adminPassword = process.env.PLAYWRIGHT_OIDC_CONSOLE_ADMIN_PASSWORD;
  const agent = process.env.PLAYWRIGHT_STATUS_AGENT_USERNAME;
  const agentPassword = process.env.PLAYWRIGHT_STATUS_AGENT_PASSWORD;
  const displayName = process.env.PLAYWRIGHT_STATUS_AGENT_NAME;
  const issuer = process.env.SYSGEC_OIDC_ISSUER;
  test.skip(!admin || !adminPassword || !agent || !agentPassword || !displayName || !issuer,
    "Domaine local temporaire et agent de recette requis");
  const realm = new URL(issuer!).pathname.split("/").filter(Boolean).at(-1);
  if (!baseURL || !["localhost", "127.0.0.1"].includes(new URL(baseURL).hostname)
    || !realm || ["master", "sysgec"].includes(realm)) {
    throw new Error("La désactivation de recette est réservée à un domaine temporaire local.");
  }
  test.setTimeout(90_000);

  const existing = await browser.newContext({ baseURL });
  const second = await browser.newContext({ baseURL });
  const fresh = await browser.newContext({ baseURL });
  try {
    const existingPage = await existing.newPage();
    await signIn(existingPage, agent!, agentPassword!, "/bannettes");
    await expect(existingPage.getByRole("heading", { name: "Aucune tâche à traiter" })).toBeVisible();
    const secondPage = await second.newPage();
    await signIn(secondPage, agent!, agentPassword!, "/bannettes");
    await expect(secondPage.getByRole("heading", { name: "Aucune tâche à traiter" })).toBeVisible();

    await signIn(page, admin!, adminPassword!, "/administration/utilisateurs");
    const [console] = await Promise.all([
      page.waitForEvent("popup"),
      page.getByRole("link", { name: /Ouvrir la gestion des utilisateurs dans Keycloak/ }).click(),
    ]);
    await expect.poll(() => new URL(console.url()).hash).toBe(`#/${realm}/users`);
    await console.getByRole("link", { name: agent, exact: true }).click();
    await expect(console).toHaveURL(/\/users\/[a-f0-9-]{36}/);
    const enabled = console.locator('input[type="checkbox"]:is([id*="enabled" i], [id*="status" i])');
    try {
      await expect(enabled).toBeVisible();
    } catch (error) {
      process.stderr.write(`${await console.getByRole("main").ariaSnapshot()}\n`);
      throw error;
    }
    await expect(enabled).toBeChecked();
    await enabled.press("Space");
    await console.getByRole("dialog").getByRole("button", { name: "Disable", exact: true }).click();
    await expect(enabled).not.toBeChecked();

    await existingPage.reload();
    await expect(existingPage.getByRole("heading", { name: "Accès aux courriers à traiter refusé" })).toBeVisible();
    await page.goto("/administration/habilitations");
    const scope = page.getByRole("row").filter({ hasText: displayName });
    await expect(scope).toHaveCount(0);

    const freshPage = await fresh.newPage();
    await signIn(freshPage, agent!, agentPassword!, "/bannettes");
    await expect(freshPage.getByText(/account is disabled/i)).toBeVisible();
    const disabledAt = Math.floor(Date.now() / 1000);
    await enabled.press("Space");
    await expect(enabled).toBeChecked();
    await expect.poll(() => Math.floor(Date.now() / 1000)).toBeGreaterThan(disabledAt);
    await signIn(freshPage, agent!, agentPassword!, "/bannettes");
    await expect(freshPage.getByRole("heading", { name: "Aucune tâche à traiter" })).toBeVisible();
    await secondPage.reload();
    await expect(secondPage.getByRole("heading", {
      name: /Accès aux courriers à traiter refusé|Connectez-vous pour consulter vos courriers à traiter/i,
    })).toBeVisible();
    await page.reload();
    await expect(scope.getByRole("cell", { name: "CASE_OFFICER", exact: true })).toBeVisible();
    await console.close();
  } finally {
    await fresh.close();
    await second.close();
    await existing.close();
  }
});
