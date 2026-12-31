import { expect, test } from "@playwright/test";

test.use({ trace: "off" });

test("formulaire sortant arabe et refus du bureau du courrier sous Keycloak", async ({ page }) => {
  const username = process.env.PLAYWRIGHT_OIDC_USERNAME;
  const password = process.env.PLAYWRIGHT_OIDC_PASSWORD;
  test.skip(!username || !password, "Compte pilote Keycloak requis");

  await page.goto("/connexion");
  await page.getByRole("link", { name: "Se connecter" }).click();
  await page.getByLabel(/username or email/i).fill(username!);
  await page.locator("input#password").fill(password!);
  await page.getByRole("button", { name: /sign in|connexion/i }).click();

  await page.goto("/sortant/nouveau?lang=ar");
  await expect(page.locator('main[lang="ar"][dir="rtl"]')).toBeVisible();
  await expect(page.getByRole("heading", { level: 1, name: "إنشاء مراسلة صادرة" })).toBeVisible();
  await expect(page.getByLabel("مشروع المراسلة")).toBeVisible();
  await page.getByRole("button", { name: "إضافة مستلم" }).click();
  await expect(page.getByRole("region", { name: "مستلمون إضافيون" }).getByRole("textbox")).toHaveCount(3);
  await page.getByRole("link", { name: "إلغاء" }).click();
  await expect(page).toHaveURL(/sortant\?lang=ar/);

  await page.goto("/registre/nouveau?lang=ar");
  await expect(page.getByRole("heading", { level: 1, name: "رُفض الوصول" })).toBeVisible();
  await expect(page.getByText("يقتصر تسجيل البريد الوارد على مكتب البريد.")).toBeVisible();
  await page.goto("/bannettes/contributions/00000000-0000-0000-0000-000000000001?lang=ar");
  await expect(page.locator('main[lang="ar"][dir="rtl"]')).toBeVisible();
  await expect(page.getByRole("heading", { level: 1, name: "طلب المساهمة غير متاح" })).toBeVisible();
});

test("formulaire entrant arabe du bureau du courrier sous identité Keycloak", async ({ page, context }) => {
  const session = process.env.PLAYWRIGHT_MAIL_OFFICE_SESSION;
  test.skip(!session, "Session de recette du bureau du courrier requise");
  await context.addCookies([{ name: "sysgec_session", value: session!, url: "http://localhost:3000", httpOnly: true }]);
  await page.goto("/registre/nouveau?lang=ar");
  await expect(page.locator('main[lang="ar"][dir="rtl"]')).toBeVisible();
  await expect(page.getByRole("heading", { level: 1, name: "تسجيل مراسلة" })).toBeVisible();
  await expect(page.getByLabel("الموضوع")).toBeVisible();
  await expect(page.getByLabel("السرية")).toBeVisible();
  await expect(page.getByText("تظهر فقط مستويات السرية المشمولة بصلاحيتك في Keycloak.", { exact: false })).toBeVisible();
  await page.getByRole("link", { name: "إلغاء" }).click();
  await expect(page).toHaveURL(/registre\?lang=ar/);
});
