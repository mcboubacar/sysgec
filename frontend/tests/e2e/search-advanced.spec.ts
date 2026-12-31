import { createHash } from "node:crypto";
import { createServer } from "node:http";
import { once } from "node:events";
import { mkdir } from "node:fs/promises";
import { join } from "node:path";
import { expect, test } from "@playwright/test";
import { EncryptJWT } from "jose";

test.use({ trace: "off", screenshot: "off", video: "off" });

test("combine les filtres, affiche l’extrait OCR et conserve les critères en paginant", async ({ page, baseURL }) => {
  const api = process.env.SYSGEC_INTERNAL_API_URL;
  const secret = process.env.PLAYWRIGHT_INCOMING_SECRET;
  test.skip(!secret, "Serveur Next isolé avec une session fictive requis");
  if (!secret || secret !== process.env.SYSGEC_SESSION_SECRET || secret.length < 32 ||
      !baseURL?.startsWith("http://127.0.0.1:") || !api?.match(/^http:\/\/127\.0\.0\.1:\d+$/)) {
    throw new Error("Configuration de recette isolée incorrecte");
  }
  test.setTimeout(90_000);
  const unit = "11111111-1111-4111-8111-111111111111";
  const searches: URLSearchParams[] = [];
  let allowed = true;
  const server = createServer((req, res) => {
    res.setHeader("Content-Type", "application/json");
    const url = new URL(req.url ?? "/", api);
    if (url.pathname === "/api/v1/me") {
      res.end(JSON.stringify({ roles: ["MAIL_OFFICE"], access: { search: allowed },
        organizational_unit_id: unit, display_name: "Recette", unit_ids: [unit] }));
    } else if (url.pathname === "/api/v1/organization/units") {
      res.end(JSON.stringify([{ id: unit, name: "Direction de recette", code: "DR" }]));
    } else if (url.pathname === "/api/v1/search") {
      searches.push(url.searchParams);
      const offset = Number(url.searchParams.get("offset") ?? "0");
      const length = offset === 0 ? 21 : 1;
      res.end(JSON.stringify(Array.from({ length }, (_, index) => ({
        correspondence_id: `22222222-2222-4222-8222-${String(offset + index + 1).padStart(12, "0")}`,
        correspondence_type: "INCOMING", reference: `ARR-RECETTE-${offset + index + 1}`,
        subject: "Planification", status: "ASSIGNED", snippet: "observatoire dans le document",
        snippet_source: "document",
      }))));
    } else {
      res.statusCode = 404;
      res.end("{}");
    }
  });
  server.listen(Number(new URL(api).port), "127.0.0.1");
  await once(server, "listening");
  try {
    const value = await new EncryptJWT({ accessToken: "test" })
      .setProtectedHeader({ alg: "dir", enc: "A256GCM" }).setExpirationTime("3m")
      .encrypt(createHash("sha256").update(secret).digest());
    await page.context().addCookies([{ name: "sysgec_session", value, url: baseURL }]);
    await page.goto("/recherche");
    await expect(page.getByRole("heading", { name: "Saisissez un critère" })).toBeVisible();
    await page.getByLabel("Mot ou expression").fill("observatoire");
    await page.getByLabel("Champ recherché").selectOption("documents");
    await page.getByLabel("Trier par").selectOption("relevance");
    await page.getByText("Ajouter des critères").click();
    await page.getByLabel("Objet").fill("Planification");
    await page.getByLabel("Entité responsable").selectOption(unit);
    await page.getByRole("button", { name: "Rechercher" }).click();
    await expect(page.getByRole("heading", { name: "Résultats · page 1" })).toBeVisible();
    await expect(page.getByRole("row")).toHaveCount(21);
    await expect(page.getByText("Document · observatoire dans le document").first()).toBeVisible();
    if (process.env.SYSGEC_DEMO_SHOTS_DIR) {
      await mkdir(process.env.SYSGEC_DEMO_SHOTS_DIR, { recursive: true });
      await page.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
      await page.screenshot({ path: join(process.env.SYSGEC_DEMO_SHOTS_DIR, "recherche-ocr.png"), fullPage: true });
    }
    expect(Object.fromEntries(searches.at(-1) ?? [])).toMatchObject({
      q: "observatoire", mode: "documents", sort: "relevance", subject: "Planification",
      unit_id: unit, offset: "0", limit: "21",
    });
    await page.getByRole("link", { name: "Page suivante" }).click();
    await expect(page.getByRole("heading", { name: "Résultats · page 2" })).toBeVisible();
    await expect(page.getByRole("row")).toHaveCount(2);
    expect(Object.fromEntries(searches.at(-1) ?? [])).toMatchObject({
      q: "observatoire", mode: "documents", sort: "relevance", subject: "Planification",
      unit_id: unit, offset: "20", limit: "21",
    });
    allowed = false;
    await page.reload();
    await expect(page.getByRole("heading", { name: "Accès à la recherche refusé" })).toBeVisible();
    await expect(page.getByRole("search")).toHaveCount(0);
    expect(searches).toHaveLength(2);
  } finally {
    server.close();
    server.closeAllConnections();
  }
});
