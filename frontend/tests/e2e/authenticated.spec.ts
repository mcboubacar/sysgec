import { test, expect } from "@playwright/test";

const username = process.env.PLAYWRIGHT_OIDC_USERNAME;
const password = process.env.PLAYWRIGHT_OIDC_PASSWORD;

test.describe("parcours OIDC authentifié", () => {
  test.skip(!username || !password, "PLAYWRIGHT_OIDC_USERNAME/PASSWORD non fournis");

  test("se connecte via Keycloak, ouvre le registre puis se déconnecte", async ({ page, context }) => {
    await page.route("http://keycloak:8080/**", (route) => route.continue({
      url: route.request().url().replace("http://keycloak:8080", "http://localhost:8080"),
    }));
    await page.goto("/registre");
    await page.getByRole("link", { name: "Se connecter" }).click();

    await page.getByLabel(/username or email/i).fill(username!);
    await page.locator("input#password").fill(password!);
    await page.getByRole("button", { name: /sign in|connexion/i }).click();

    await expect(page).toHaveURL(/\/$/);
    await expect.poll(async () => (await context.cookies()).some((cookie) => cookie.name === "sysgec_session")).toBe(true);
    await page.goto("/registre");
    await expect(page.getByRole("heading", { name: "Courrier entrant" })).toBeVisible();
    await expect(page.getByText("Connectez-vous pour ouvrir le registre")).not.toBeVisible();
    await page.goto("/api/auth/logout");
    await expect(page).toHaveURL(/\/$/);
    await expect.poll(async () => (await context.cookies()).some((cookie) => cookie.name === "sysgec_session")).toBe(false);
  });
});
