import { expect, test } from "@playwright/test";

test.use({ trace: "off" });

test("connexion arabe et retour au tableau de bord après Keycloak", async ({ page }) => {
  const username = process.env.PLAYWRIGHT_OIDC_USERNAME;
  const password = process.env.PLAYWRIGHT_OIDC_PASSWORD;
  test.skip(!username || !password, "Compte pilote Keycloak requis");

  await page.goto("/?lang=ar");
  await expect(page).toHaveURL(/connexion\?lang=ar/);
  await expect(page.locator('main[lang="ar"][dir="rtl"]')).toBeVisible();
  await page.getByRole("link", { name: "تسجيل الدخول" }).click();
  await page.getByLabel(/username or email/i).fill(username!);
  await page.locator("input#password").fill(password!);
  await page.getByRole("button", { name: /sign in|connexion/i }).click();
  await expect(page).toHaveURL(/\/?lang=ar/);
  await expect(page.getByRole("heading", { name: /مرحبًا/ })).toBeVisible();
});

test("profil arabe et refus d’administration sous Keycloak pilote", async ({ page }) => {
  const username = process.env.PLAYWRIGHT_OIDC_USERNAME;
  const password = process.env.PLAYWRIGHT_OIDC_PASSWORD;
  test.skip(!username || !password, "Compte pilote Keycloak requis");

  await page.goto("/connexion");
  await page.getByRole("link", { name: "Se connecter" }).click();
  await page.getByLabel(/username or email/i).fill(username!);
  await page.locator("input#password").fill(password!);
  await page.getByRole("button", { name: /sign in|connexion/i }).click();
  await page.goto("/profil?lang=ar");
  await expect(page.locator('main[lang="ar"][dir="rtl"]')).toBeVisible();
  await expect(page.getByRole("heading", { level: 1, name: "ملفي الشخصي" })).toBeVisible();
  await expect(page.getByText("موظف معالجة")).toBeVisible();
  await page.goto("/administration?lang=ar");
  await expect(page.getByRole("heading", { name: "رُفض الوصول" })).toBeVisible();
});

test("administration arabe du responsable fonctionnel sous identité Keycloak", async ({ page, context }) => {
  const session = process.env.PLAYWRIGHT_FUNCTIONAL_ADMIN_SESSION;
  test.skip(!session, "Session de recette de l’administrateur fonctionnel requise");
  await context.addCookies([{ name: "sysgec_session", value: session!, url: "http://localhost:3000", httpOnly: true }]);

  await page.goto("/administration?lang=ar");
  await expect(page.getByRole("heading", { level: 1, name: "الإدارة" })).toBeVisible();
  await page.getByRole("link", { name: /الوحدات والنطاقات/ }).click();
  await expect(page).toHaveURL(/lang=ar/);
  await expect(page.getByRole("heading", { name: "إنشاء وحدة" })).toBeVisible();
  await expect(page.locator('form input[name="lang"][value="ar"]')).toBeAttached();
  await page.goto("/administration/utilisateurs?lang=ar");
  await expect(page.getByRole("heading", { level: 1, name: "المستخدمون والأدوار" })).toBeVisible();
  await expect(page.getByRole("link", { name: /فتح إدارة المستخدمين في Keycloak/ })).toBeVisible();
  await page.goto("/administration/habilitations?lang=ar");
  await expect(page.getByRole("heading", { level: 1, name: "الأدوار والصلاحيات" })).toBeVisible();
  await expect(page.getByRole("link", { name: /إدارة الأدوار في Keycloak/ })).toBeVisible();
});

test("journal d’audit arabe sous identité Keycloak habilitée", async ({ page, context }) => {
  const session = process.env.PLAYWRIGHT_AUDITOR_SESSION;
  test.skip(!session, "Session de recette de l’auditeur requise");
  await context.addCookies([{ name: "sysgec_session", value: session!, url: "http://localhost:3000", httpOnly: true }]);
  await page.goto("/administration/audit?lang=ar");
  await expect(page.getByRole("heading", { level: 1, name: "سجل التدقيق" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "الأحداث المسجلة" })).toBeVisible();
  await expect(page.getByRole("columnheader", { name: "الإجراء" })).toBeVisible();
  await expect(page.getByRole("navigation", { name: "صفحات النتائج" })).toBeVisible();
});
