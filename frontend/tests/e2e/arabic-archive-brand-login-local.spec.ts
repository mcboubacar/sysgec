import { expect, test } from "@playwright/test";
import { archiveRetentionContent } from "../../lib/archive-translations";

test.use({ trace: "off" });

test("la conservation connue est traduite sans changer la règle source", () => {
  expect(archiveRetentionContent("Recette de confidentialité locale", "ar")).toEqual({
    text: "التحقق المحلي من السرية", language: "ar",
  });
  expect(archiveRetentionContent("Règle future", "ar")).toEqual({
    text: "Règle future", language: "fr",
  });
});

test("la connexion arabe est accessible depuis la page française et conserve la langue", async ({ page }) => {
  const username = process.env.PLAYWRIGHT_OIDC_USERNAME;
  const password = process.env.PLAYWRIGHT_OIDC_PASSWORD;
  test.skip(!username || !password, "Compte pilote Keycloak requis");

  await page.goto("/connexion");
  await page.getByRole("navigation", { name: "Langue de l’interface" }).getByRole("link", { name: "العربية" }).click();
  await expect(page).toHaveURL(/connexion\?lang=ar/);
  await expect(page.locator('main[lang="ar"][dir="rtl"]')).toBeVisible();
  await page.getByRole("link", { name: "تسجيل الدخول" }).click();
  await expect(page.getByText("تسجيل الدخول إلى حسابك")).toBeVisible();
  await page.locator("input#username").fill(username!);
  await page.locator("input#password").fill(password!);
  await page.getByRole("button", { name: "تسجيل دخول" }).click();
  await expect(page.locator('.shell[lang="ar"][dir="rtl"]')).toBeVisible();
  await expect(page.getByRole("link", { name: "MCB — SYSGEC" })).toHaveAttribute("href", "/?lang=ar");
});

test("Keycloak présente le formulaire d’identifiants en arabe", async ({ page }) => {
  await page.goto("/api/auth/login?returnTo=%2F%3Flang%3Dar");
  await expect(page.getByText("تسجيل الدخول إلى حسابك")).toBeVisible();
  await expect(page.getByText("اسم المستخدم أو البريد الإلكتروني")).toBeVisible();
  await expect(page.getByText("كلمة المرور")).toBeVisible();
});

test("le bureau du courrier lit la conservation traduite dans les archives arabes", async ({ page, context }) => {
  const session = process.env.PLAYWRIGHT_MAIL_OFFICE_SESSION;
  test.skip(!session, "Session Keycloak du bureau du courrier requise");
  await context.addCookies([{ name: "sysgec_session", value: session!, url: "http://localhost:3000", httpOnly: true }]);
  await page.goto("/archives?lang=ar");
  await expect(page.getByRole("heading", { level: 1, name: "الأرشيف" })).toBeVisible();
  await expect(page.getByRole("cell", { name: "التحقق المحلي من السرية" }).first()).toBeVisible();
  await expect(page.getByRole("cell", { name: "عرض تجريبي محلي" }).first()).toBeVisible();
});
