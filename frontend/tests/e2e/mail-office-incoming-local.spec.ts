import path from "node:path";
import { expect, test } from "@playwright/test";

test.use({ trace: "off", screenshot: "off", video: "off" });

test("test-mail-office enregistre, archive le scan et transmet une arrivée", async ({ page, context, baseURL }) => {
  const session = process.env.PLAYWRIGHT_MAIL_OFFICE_SESSION;
  test.skip(!session || baseURL !== "http://localhost:3000", "Session Keycloak locale du bureau du courrier requise");
  test.setTimeout(90_000);
  const subject = `RECETTE-BC-TRANSMISSION-${Date.now()}`;
  await context.addCookies([{ name: "sysgec_session", value: session!, url: baseURL!, httpOnly: true }]);

  await page.goto("/");
  await page.getByRole("link", { name: "Enregistrer un courrier entrant" }).click();
  await expect(page).toHaveURL(/\/registre\/nouveau$/);
  await page.getByLabel("Objet").fill(subject);
  await page.getByLabel("Date de réception").fill("2026-12-31T10:00");
  await page.getByLabel("Expéditeur", { exact: true }).fill("Expéditeur de recette");
  await page.getByRole("button", { name: "Enregistrer le courrier" }).click();
  await expect(page).toHaveURL(/\/registre\?created=1$/);

  const row = page.getByRole("row").filter({ hasText: subject });
  await expect(row).toBeVisible();
  await row.getByRole("link", { name: "Plus d’infos" }).click();
  await expect(page.getByRole("button", { name: "Transmettre à la ventilation" })).toHaveCount(0);

  const scan = path.resolve(process.cwd(), "../docs/fixtures/generated/PIL-GENERIC-SCAN.pdf");
  await page.getByLabel("Scan du courrier (PDF)").setInputFiles(scan);
  await page.getByRole("button", { name: "Déposer et archiver le scan" }).click();
  await expect(page.getByRole("button", { name: "Transmettre à la ventilation" })).toBeVisible();
  await page.getByRole("button", { name: "Transmettre à la ventilation" }).click();
  await expect(page.locator(".detail-grid dd").filter({ hasText: "À ventiler" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Ventiler le courrier" })).toHaveCount(0);
});
