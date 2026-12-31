import { randomBytes, randomUUID } from "node:crypto";
import { expect, test, type Page } from "@playwright/test";

test.use({ actionTimeout: 12_000 });

async function login(page: Page, username: string, password: string) {
  await page.locator("#username").fill(username);
  await page.locator("#password").fill(password);
  await page.getByRole("button", { name: /sign in|connexion/i }).click();
}

async function assignRealmRole(console: Page, role: string) {
  await console.getByRole("button", { name: "Assign role", exact: true }).click();
  const assign = console.getByRole("dialog");
  await assign.getByRole("button", { name: /filter by clients/i }).click();
  await assign.getByText("Filter by realm roles", { exact: true }).click();
  await assign.getByRole("row", { name: new RegExp(role) }).getByRole("checkbox").check();
  await assign.getByRole("button", { name: "Assign", exact: true }).click();
  await expect(console.getByRole("row", { name: new RegExp(role) })).toBeVisible();
}

test("provisionne un agent Keycloak puis synchronise son unité et ses rôles", async ({ page, browser, baseURL }) => {
  const admin = process.env.PLAYWRIGHT_OIDC_CONSOLE_ADMIN_USERNAME;
  const adminPassword = process.env.PLAYWRIGHT_OIDC_CONSOLE_ADMIN_PASSWORD;
  const unitCode = process.env.PLAYWRIGHT_PROVISIONING_UNIT_CODE;
  const unitName = process.env.PLAYWRIGHT_PROVISIONING_UNIT_NAME;
  const targetCode = process.env.PLAYWRIGHT_REASSIGNMENT_UNIT_CODE;
  const targetName = process.env.PLAYWRIGHT_REASSIGNMENT_UNIT_NAME;
  const oldReference = process.env.PLAYWRIGHT_REASSIGNMENT_SOURCE_REFERENCE;
  const newReference = process.env.PLAYWRIGHT_REASSIGNMENT_TARGET_REFERENCE;
  const issuer = process.env.SYSGEC_OIDC_ISSUER;
  test.skip(!admin || !adminPassword || !unitCode || !unitName || !targetCode || !targetName
    || !oldReference || !newReference || !issuer, "Domaine, unités et courriers de recette requis");
  if (!baseURL || !["localhost", "127.0.0.1"].includes(new URL(baseURL).hostname)) {
    throw new Error("Ce scénario utilise une pile SYSGEC locale de recette.");
  }
  test.setTimeout(120_000);
  const realm = new URL(issuer!).pathname.split("/").filter(Boolean).at(-1);
  if (!realm || ["master", "sysgec"].includes(realm)) {
    throw new Error("La création de comptes de recette est réservée à un domaine Keycloak temporaire.");
  }
  const username = `recette-agent-${randomUUID().slice(0, 8)}`;
  const email = `${username}@example.test`;
  const password = `Re!${randomBytes(20).toString("hex")}`;
  const displayName = `Agent ${username}`;

  await page.goto("/api/auth/login?returnTo=/administration/utilisateurs");
  await login(page, admin!, adminPassword!);
  await expect(page.getByRole("heading", { name: "Utilisateurs et rôles", exact: true })).toBeVisible();
  const [console] = await Promise.all([
    page.waitForEvent("popup"),
    page.getByRole("link", { name: /Ouvrir la gestion des utilisateurs dans Keycloak/ }).click(),
  ]);
  await expect.poll(() => new URL(console.url()).hash).toBe(`#/${realm}/users`);

  await console.getByText(/^(Add|Create) user$/i).click();
  const usernameField = console.locator('input[name="username"]');
  const forbidden = console.getByText(/^Forbidden, permissions? needed:/);
  await expect(usernameField.or(forbidden)).toBeVisible();
  if (await forbidden.isVisible()) throw new Error(await forbidden.innerText());
  await usernameField.fill(username);
  await console.locator('input[name="email"]').fill(email);
  await console.locator('input[name="firstName"]').fill("Agent");
  await console.locator('input[name="lastName"]').fill(username);
  const unitField = console.getByLabel(/Code unité SYSGEC/);
  await unitField.fill("INCONNUE-E2E");
  await console.getByRole("button", { name: "Create", exact: true }).click();
  await expect(console).toHaveURL(/\/users\/[a-f0-9-]{36}/);

  await console.getByRole("tab", { name: "Credentials", exact: true }).click();
  await console.getByRole("button", { name: "Set password", exact: true }).click();
  const credentials = console.getByRole("dialog");
  const passwordFields = credentials.locator('input[type="password"]');
  await expect(passwordFields).toHaveCount(2);
  await passwordFields.first().fill(password);
  await passwordFields.last().fill(password);
  const temporary = credentials.getByTestId("temporaryPassword");
  await expect(temporary).toBeChecked();
  await temporary.press("Space");
  await expect(temporary).not.toBeChecked();
  await credentials.getByRole("button", { name: "Save", exact: true }).click();
  const confirmation = console.getByRole("dialog");
  const confirmPassword = confirmation.getByRole("button", { name: /^(Save password|Set password|Reset password|Confirm|Save)$/i });
  await confirmPassword.click();

  await console.getByRole("tab", { name: "Role mapping", exact: true }).click();
  await assignRealmRole(console, "CASE_OFFICER");

  const agent = await browser.newContext({ baseURL });
  try {
    const agentPage = await agent.newPage();
    await agentPage.goto("/api/auth/login?returnTo=/");
    const callback = agentPage.waitForResponse(response => new URL(response.url()).pathname === "/api/auth/callback");
    await login(agentPage, username, password);
    const callbackResponse = await callback;
    expect(callbackResponse.status()).toBe(307);
    const sessionHeader = (await callbackResponse.headersArray()).find(header =>
      header.name.toLowerCase() === "set-cookie" && header.value.startsWith("sysgec_session="),
    );
    expect(sessionHeader?.value.length).toBeLessThan(4096);
    await expect(agentPage).toHaveURL(/\/connexion$/);
    await expect.poll(async () => (await agent.cookies()).some(cookie => cookie.name === "sysgec_session")).toBe(true);
    await expect(agentPage.getByRole("alert").filter({ hasText: /unité de rattachement/ })).toBeVisible();

    await console.getByRole("tab", { name: "Details", exact: true }).click();
    await unitField.fill(unitCode!);
    await console.getByRole("button", { name: "Save", exact: true }).click();
    await console.reload();
    await expect(unitField).toHaveValue(unitCode!);
    await agent.clearCookies();
    await agentPage.goto("/api/auth/login?returnTo=/");
    await login(agentPage, username, password);
    await expect(agentPage.getByRole("heading", { name: `Bonjour, ${displayName}` })).toBeVisible();
    await expect(agentPage.getByRole("link", { name: "Administration", exact: true })).toHaveCount(0);
    await agentPage.getByRole("link", { name: "Mes courriers à traiter", exact: true }).click();
    await expect(agentPage.getByRole("heading", { name: "Mes courriers à traiter", exact: true })).toBeVisible();
    await agentPage.goto("/administration");
    await expect(agentPage.getByRole("heading", { name: "Accès refusé", exact: true })).toBeVisible();

    await page.goto("/administration/habilitations");
    const scopedUser = page.getByRole("row").filter({ hasText: displayName });
    await expect(scopedUser).toHaveCount(1);
    await expect(scopedUser.getByRole("cell", { name: "CASE_OFFICER", exact: true })).toBeVisible();
    await expect(scopedUser.getByRole("cell", { name: unitName, exact: true })).toBeVisible();

    await agentPage.goto("/registre");
    const oldMail = agentPage.getByRole("link", { name: oldReference, exact: true });
    await expect(oldMail).toBeVisible();
    const oldMailPath = (await oldMail.getAttribute("href"))!;
    await expect(agentPage.getByRole("link", { name: newReference, exact: true })).toHaveCount(0);

    await unitField.fill(targetCode!);
    await console.getByRole("button", { name: "Save", exact: true }).click();
    await console.reload();
    await expect(unitField).toHaveValue(targetCode!);

    const transferred = await browser.newContext({ baseURL });
    try {
      const transferredPage = await transferred.newPage();
      await transferredPage.goto("/api/auth/login?returnTo=/registre");
      await login(transferredPage, username, password);
      await expect(transferredPage.getByRole("link", { name: newReference, exact: true })).toBeVisible();
      const transferSecond = Math.floor(Date.now() / 1000);
      await expect(transferredPage.getByRole("link", { name: oldReference, exact: true })).toHaveCount(0);
      await transferredPage.goto(oldMailPath);
      await expect(transferredPage.getByRole("heading", { name: "Accès au courrier refusé", exact: true })).toBeVisible();

      await agentPage.goto("/registre");
      await expect(agentPage.getByRole("heading", { name: "Accès au courrier entrant refusé", exact: true })).toBeVisible();
      await page.reload();
      await expect(scopedUser).toHaveCount(1);
      await expect(scopedUser.getByRole("cell", { name: targetName, exact: true })).toBeVisible();

      await console.getByRole("tab", { name: "Role mapping", exact: true }).click();
      await assignRealmRole(console, "ARCHIVE_READER");
      await expect.poll(() => Math.floor(Date.now() / 1000)).toBeGreaterThan(transferSecond);
      const elevated = await browser.newContext({ baseURL });
      const revoked = await browser.newContext({ baseURL });
      try {
        const elevatedPage = await elevated.newPage();
        await elevatedPage.goto("/api/auth/login?returnTo=/");
        await login(elevatedPage, username, password);
        await elevatedPage.getByRole("complementary", { name: "Navigation principale" })
          .getByRole("link", { name: "Archives", exact: true }).click();
        await expect(elevatedPage.getByRole("heading", { name: "Archives", exact: true })).toBeVisible();
        await expect(elevatedPage.getByRole("heading", { name: "Accès aux archives refusé" })).toHaveCount(0);
        const elevatedSecond = Math.floor(Date.now() / 1000);
        await page.reload();
        const readerScope = scopedUser.filter({ has: page.getByRole("cell", { name: "ARCHIVE_READER", exact: true }) });
        await expect(readerScope.getByRole("cell", { name: targetName, exact: true })).toBeVisible();

        const readerRole = console.getByRole("row", { name: /ARCHIVE_READER/ });
        await readerRole.getByRole("checkbox").check();
        await console.getByRole("button", { name: "Unassign", exact: true }).click();
        await console.getByRole("dialog").getByRole("button", { name: /^(Remove|Unassign)$/i }).click();
        await expect(readerRole).toHaveCount(0);
        await expect.poll(() => Math.floor(Date.now() / 1000)).toBeGreaterThan(elevatedSecond);

        const revokedPage = await revoked.newPage();
        await revokedPage.goto("/api/auth/login?returnTo=/archives");
        await login(revokedPage, username, password);
        await expect(revokedPage.getByRole("heading", { name: "Accès aux archives refusé" })).toBeVisible();
        await elevatedPage.goto("/archives");
        await expect(elevatedPage.getByRole("heading", { name: "Accès aux archives refusé" })).toBeVisible();
        await revokedPage.goto("/registre");
        await expect(revokedPage.getByRole("link", { name: newReference, exact: true })).toBeVisible();
        await page.reload();
        await expect(readerScope).toHaveCount(0);
        await expect(scopedUser).toHaveCount(1);
        await expect(scopedUser.getByRole("cell", { name: targetName, exact: true })).toBeVisible();
      } finally {
        await elevated.close();
        await revoked.close();
      }

      await transferredPage.goto("/api/auth/logout");
      await expect(transferredPage).toHaveURL(/\/connexion$/);
      await expect.poll(async () => (await transferred.cookies()).some(cookie =>
        ["sysgec_session", "sysgec_oidc_logout"].includes(cookie.name),
      )).toBe(false);
    } finally {
      await transferred.close();
    }
  } finally {
    await agent.close();
    await console.close();
  }
});
