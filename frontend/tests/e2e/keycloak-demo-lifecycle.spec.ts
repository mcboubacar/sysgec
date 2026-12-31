import { randomBytes, randomUUID } from "node:crypto";
import { expect, test, type Locator, type Page } from "@playwright/test";

test.use({ trace: "off", screenshot: "off", video: "off", actionTimeout: 15_000 });

async function fillPassword(field: Locator, password: string) {
  await expect(field).toBeVisible();
  try {
    await field.fill(password);
  } catch {
    // Le journal d’une erreur de remplissage peut contenir la valeur saisie.
    throw new Error("Impossible de renseigner le mot de passe Keycloak.");
  }
}

async function setPassword(admin: Page, password: string) {
  await admin.getByRole("tab", { name: "Credentials", exact: true }).click();
  await admin.getByRole("button", { name: "Set password", exact: true }).click();
  const dialog = admin.getByRole("dialog");
  const fields = dialog.locator('input[type="password"]');
  await expect(fields).toHaveCount(2);
  await fillPassword(fields.first(), password);
  await fillPassword(fields.last(), password);
  const temporary = dialog.getByTestId("temporaryPassword");
  await expect(temporary).toBeChecked();
  await temporary.press("Space");
  await expect(temporary).not.toBeChecked();
  await dialog.getByRole("button", { name: "Save", exact: true }).click();
  await dialog.getByRole("button", { name: /^(Save password|Set password|Reset password|Confirm)$/i }).click();
  await expect(dialog).toHaveCount(0);
}

async function assignRole(admin: Page, role: "CASE_OFFICER" | "ARCHIVE_READER") {
  await admin.getByRole("button", { name: "Assign role", exact: true }).click();
  const dialog = admin.getByRole("dialog");
  await dialog.getByRole("button", { name: /filter by clients/i }).click();
  await dialog.getByText("Filter by realm roles", { exact: true }).click();
  const roleRow = admin.getByRole("row").filter({ has: admin.getByText(role, { exact: true }) });
  await roleRow.getByRole("checkbox").check();
  await dialog.getByRole("button", { name: "Assign", exact: true }).click();
  await expect(dialog).toHaveCount(0);
  await expect(roleRow).toBeVisible();
  return roleRow;
}

async function removeCreatedUser(admin: Page, userUrl: string, username: string, realm: string, id: string) {
  await admin.goto(userUrl);
  await admin.reload();
  await expect(admin.locator('input[name="username"]')).toHaveValue(username);
  await admin.getByRole("button", { name: /^Actions?$/i }).click();
  await admin.getByText(/^Delete( user)?$/i).click();
  const [deletion] = await Promise.all([
    admin.waitForResponse(response => response.request().method() === "DELETE"
      && new URL(response.url()).pathname === `/admin/realms/${realm}/users/${id}`),
    admin.getByRole("dialog").getByRole("button", { name: /^Delete( user)?$/i }).click(),
  ]);
  expect(deletion.status()).toBe(204);
}

test("test-system crée un agent, modifie ses droits et le désactive en session ouverte", async ({
  page, browser, baseURL,
}) => {
  test.skip(process.env.PLAYWRIGHT_DEMO_LIFECYCLE !== "1", "Recette de la démo locale sur demande");
  test.setTimeout(150_000);
  const password = process.env.PLAYWRIGHT_DEMO_PASSWORD;
  const issuer = process.env.SYSGEC_OIDC_ISSUER;
  const unit = process.env.PLAYWRIGHT_PROVISIONING_UNIT_CODE;
  if (!baseURL || !issuer || !password || !unit) throw new Error("Configuration de recette incomplète.");
  const keycloak = new URL(issuer);
  const realm = keycloak.pathname.match(/^\/realms\/(sysgec-cycle(?:-[a-z0-9-]+)?)\/?$/)?.[1];
  if (![new URL(baseURL), keycloak].every(url => ["localhost", "127.0.0.1"].includes(url.hostname))
    || !realm) {
    throw new Error("Ce scénario exige un domaine de recette local temporaire sysgec-cycle.");
  }

  async function login(target: Page, name: string, secret: string, path: string) {
    await target.goto(`/api/auth/login?returnTo=${encodeURIComponent(path)}`);
    await expect(target.locator("#username")).toBeVisible({ timeout: 30_000 });
    expect(new URL(target.url()).origin).toBe(keycloak.origin);
    await target.locator("#username").fill(name);
    await fillPassword(target.locator("#password"), secret);
    await target.locator("#kc-login").click();
  }

  const username = `recette-agent-${randomUUID().slice(0, 12)}`;
  const agentPassword = `Re!${randomBytes(20).toString("hex")}`;
  await login(page, "test-system", password, "/administration/utilisateurs");
  const [admin] = await Promise.all([
    page.waitForEvent("popup"),
    page.getByRole("link", { name: /Ouvrir la gestion des utilisateurs dans Keycloak/ }).click(),
  ]);
  const consoleUrl = new URL(`/admin/${realm}/console/#/${realm}/users`, keycloak);
  await expect(admin).toHaveURL(consoleUrl.href, { timeout: 30_000 });
  await admin.getByText(/^(Add|Create) user$/i).click();
  await admin.locator('input[name="username"]').fill(username);
  await admin.locator('input[name="email"]').fill(`${username}@example.test`);
  await admin.locator('input[name="firstName"]').fill("Agent");
  await admin.locator('input[name="lastName"]').fill(username);
  await admin.getByLabel(/Code unité SYSGEC/).fill(unit);
  const [created] = await Promise.all([
    admin.waitForResponse(response => response.request().method() === "POST"
      && response.url() === `${keycloak.origin}/admin/realms/${realm}/users`),
    admin.getByRole("button", { name: "Create", exact: true }).click(),
  ]);
  expect(created.status()).toBe(201);
  const id = created.headers().location?.split("/").at(-1);
  if (!id || !/^[a-f0-9-]{36}$/.test(id)) throw new Error("Identifiant Keycloak absent.");
  const userUrl = `${consoleUrl.href}/${id}/settings`;
  process.stdout.write(`${username} ${id}\n`);

  const agent = await browser.newContext({ baseURL });
  const elevated = await browser.newContext({ baseURL });
  const auditor = await browser.newContext({ baseURL });
  try {
    await expect(admin).toHaveURL(userUrl);
    await expect(admin.getByLabel(/Code unité SYSGEC/)).toHaveValue(unit);
    await page.goto("/administration/audit");
    await expect(page.getByRole("heading", { name: "Accès refusé" })).toBeVisible();
    const journal = await auditor.newPage();
    await login(journal, "test-auditor", password, "/administration/audit");
    await expect(journal.getByRole("heading", { name: "Événements enregistrés" })).toBeVisible();
    const rows = journal.locator("tbody tr");
    const knownActors = await rows.locator("td:last-child").allTextContents();
    await setPassword(admin, agentPassword);
    await admin.getByRole("tab", { name: "Role mapping", exact: true }).click();
    await assignRole(admin, "CASE_OFFICER");
    const current = await agent.newPage();
    await login(current, username, agentPassword, "/");
    await expect(current.getByRole("heading", { name: `Bonjour, Agent ${username}` })).toBeVisible();
    await journal.reload();
    const provisioned = rows.filter({ hasText: "OIDC_ACCOUNT_PROVISIONED" }).first();
    const actor = await provisioned.locator("td:last-child").innerText();
    expect(actor).toMatch(/^[a-f0-9-]{36}$/);
    expect(knownActors).not.toContain(actor);
    await expect(current.getByRole("link", { name: "Archives", exact: true })).toHaveCount(0);
    const denied = { name: "Accès aux archives refusé" };
    await current.goto("/archives");
    await expect(current.getByRole("heading", denied)).toBeVisible();

    // Le backend exige un jeton émis après la dernière synchronisation, à la seconde près.
    const firstLogin = Math.floor(Date.now() / 1000);
    const archiveRole = await assignRole(admin, "ARCHIVE_READER");
    await expect.poll(() => Math.floor(Date.now() / 1000)).toBeGreaterThan(firstLogin);
    const reader = await elevated.newPage();
    await login(reader, username, agentPassword, "/archives");
    const archives = reader.getByRole("heading", { name: /Aucune archive|dossiers archivés/ });
    const refused = reader.getByRole("heading", denied);
    await expect(archives).toBeVisible();

    const readerLogin = Math.floor(Date.now() / 1000);
    await archiveRole.getByRole("checkbox").check();
    await admin.getByRole("button", { name: "Unassign", exact: true }).click();
    await admin.getByRole("dialog").getByRole("button", { name: /^(Remove|Unassign)$/i }).click();
    await expect(archiveRole).toHaveCount(0);
    // Avec le même jeton, le retrait doit s'appliquer avant toute nouvelle connexion.
    await reader.reload();
    await expect(refused).toBeVisible();
    await expect(archives).toHaveCount(0);
    await reader.goto("/bannettes");
    await expect(reader.getByRole("heading", { name: /Aucune tâche à traiter|Dossiers en attente/ })).toBeVisible();
    await journal.reload();
    const roleChanges = rows.filter({ hasText: actor }).filter({ hasText: "OIDC_ROLE_SCOPES_SYNCHRONIZED" });
    await expect(roleChanges).toHaveCount(2);
    await expect.poll(() => Math.floor(Date.now() / 1000)).toBeGreaterThan(readerLogin);
    await agent.clearCookies();
    await login(current, username, agentPassword, "/archives");
    await expect(current.getByRole("heading", denied)).toBeVisible();
    await reader.goto("/archives");
    await expect(refused).toBeVisible();
    await current.goto("/bannettes");
    await expect(current.getByRole("heading", { name: /Aucune tâche à traiter|Dossiers en attente/ })).toBeVisible();

    await admin.getByRole("tab", { name: "Details", exact: true }).click();
    const enabled = admin.getByRole("checkbox", { name: /^(Enabled|Disabled)$/i });
    await expect(enabled).toBeChecked();
    await enabled.press("Space");
    const [disabled] = await Promise.all([
      admin.waitForResponse(response => response.request().method() === "PUT"
        && response.url() === `${keycloak.origin}/admin/realms/${realm}/users/${id}`),
      admin.getByRole("dialog").getByRole("button", { name: "Disable", exact: true }).click(),
    ]);
    expect(disabled.status()).toBe(204);
    await expect(enabled).not.toBeChecked();
    await current.reload();
    await expect(current.getByRole("heading", { name: "Accès aux courriers à traiter refusé" })).toBeVisible();
    await current.goto("/archives");
    await expect(current.getByRole("heading", denied)).toBeVisible();
    await elevated.clearCookies();
    await login(reader, username, agentPassword, "/bannettes");
    await expect(reader.getByText(/account is disabled/i)).toBeVisible();
    await journal.reload();
    const actions = rows.filter({ hasText: actor }).locator("td:nth-child(2)");
    await expect(actions.filter({ hasText: "KEYCLOAK_ACCOUNT_DISABLED" })).toHaveCount(1);
    await expect(actions.filter({ hasText: "OIDC_ROLE_SCOPES_SYNCHRONIZED" })).toHaveCount(2);
    expect(await actions.allTextContents()).toEqual(expect.arrayContaining([
      "OIDC_ACCOUNT_PROVISIONED", "AUTHENTICATED", "LIST_ARCHIVE_DENIED",
      "ARCHIVE_LISTED", "MY_TASKS_READ", "OIDC_ACCOUNT_DENIED",
    ]));
  } finally {
    try {
      await removeCreatedUser(admin, userUrl, username, realm, id);
    } finally {
      await Promise.all([auditor.close(), elevated.close(), agent.close()]);
    }
  }
});
