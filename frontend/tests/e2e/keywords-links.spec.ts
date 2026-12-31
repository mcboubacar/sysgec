import { createHash } from "node:crypto";
import { createServer } from "node:http";
import { once } from "node:events";
import { mkdir } from "node:fs/promises";
import { join } from "node:path";
import { expect, test } from "@playwright/test";
import { EncryptJWT } from "jose";

test.use({ trace: "off", screenshot: "off", video: "off" });

test("classe et relie un courrier depuis sa fiche sans exposer les actions au lecteur", async ({ page, baseURL }) => {
  const api = process.env.SYSGEC_INTERNAL_API_URL;
  const secret = process.env.PLAYWRIGHT_INCOMING_SECRET;
  test.skip(!secret, "Serveur Next isolé avec une session fictive requis");
  if (!secret || secret !== process.env.SYSGEC_SESSION_SECRET || secret.length < 32 ||
      !baseURL?.startsWith("http://127.0.0.1:") || !api?.match(/^http:\/\/127\.0\.0\.1:\d+$/)) {
    throw new Error("Configuration de recette isolée incorrecte");
  }
  test.setTimeout(90_000);
  const id = "22222222-2222-4222-8222-222222222222";
  const targetId = "33333333-3333-4333-8333-333333333333";
  const resource = `/api/v1/correspondences/${id}`;
  const requests: { method: string; path: string; body: Record<string, unknown> }[] = [];
  const item = {
    id, reference: "ARR-RECETTE-1", subject: "Dossier de recette", summary: null,
    received_at: "2026-12-28T11:00:00Z", priority: "NORMAL", confidentiality: "NORMAL",
    row_version: 2, status: "REGISTERED", archive_status: "ACTIVE", can_handle: false,
  };
  let roles = ["MAIL_OFFICE"];
  let keywords = ["initial"];
  const links = [{
    correspondence_id: "44444444-4444-4444-8444-444444444444",
    reference: "DEP-ARCHIVE-1", subject: "Réponse conservée", correspondence_type: "OUTGOING",
    relation: "REPLY_TO", direction: "target_to_source", archived: true,
  }];
  const server = createServer(async (req, res) => {
    res.setHeader("Content-Type", "application/json");
    const path = req.url ?? "";
    if (req.method === "PUT" || req.method === "POST") {
      let raw = "";
      for await (const chunk of req) raw += chunk;
      const body = JSON.parse(raw) as Record<string, unknown>;
      requests.push({ method: req.method, path, body });
      if (path === resource + "/keywords" && req.method === "PUT") {
        keywords = body.keywords as string[];
        item.row_version += 1;
        res.end(JSON.stringify(keywords));
      } else if (path === resource + "/links" && req.method === "POST") {
        links.push({ correspondence_id: targetId, reference: String(body.target_reference),
          subject: "Dossier suivi", correspondence_type: "INCOMING", relation: String(body.relation),
          direction: "source_to_target", archived: false });
        item.row_version += 1;
        res.statusCode = 201;
        res.end(JSON.stringify(links.at(-1)));
      } else {
        res.statusCode = 404;
        res.end("{}");
      }
    } else if (path === "/api/v1/me") {
      res.end(JSON.stringify({ roles, access: {}, display_name: "Recette", unit_ids: [] }));
    } else if (path === "/api/v1/organization/units") {
      res.end("[]");
    } else if (path === resource) {
      res.end(JSON.stringify(item));
    } else if (path === resource + "/keywords") {
      res.end(JSON.stringify(keywords));
    } else if (path === resource + "/links") {
      res.end(JSON.stringify(links));
    } else {
      res.end("[]");
    }
  });
  server.listen(Number(new URL(api).port), "127.0.0.1");
  await once(server, "listening");
  try {
    const value = await new EncryptJWT({ accessToken: "test" })
      .setProtectedHeader({ alg: "dir", enc: "A256GCM" }).setExpirationTime("3m")
      .encrypt(createHash("sha256").update(secret).digest());
    await page.context().addCookies([{ name: "sysgec_session", value, url: baseURL }]);
    await page.goto(`/registre/${id}`);
    await expect(page.getByRole("heading", { name: "Mots-clés" })).toBeVisible();
    await expect(page.getByRole("link", { name: "DEP-ARCHIVE-1" })).toHaveAttribute("href", "/archives?reference=DEP-ARCHIVE-1");
    await page.getByLabel("Un mot-clé par ligne").fill("budget\nplanification");
    await page.getByRole("button", { name: "Enregistrer les mots-clés" }).click();
    await expect(page.getByText("Mots-clés enregistrés.", { exact: true })).toBeVisible();
    await page.getByLabel("Référence du courrier lié").fill("ARR-RECETTE-2");
    await page.getByLabel("Type de lien").selectOption("FOLLOW_UP_TO");
    await page.getByRole("button", { name: "Lier les courriers" }).click();
    await expect(page.getByText("Lien ajouté.", { exact: true })).toBeVisible();
    await expect(page.getByRole("link", { name: "ARR-RECETTE-2" })).toHaveAttribute("href", `/registre/${targetId}`);
    if (process.env.SYSGEC_DEMO_SHOTS_DIR) {
      await mkdir(process.env.SYSGEC_DEMO_SHOTS_DIR, { recursive: true });
      await page.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
      await page.screenshot({ path: join(process.env.SYSGEC_DEMO_SHOTS_DIR, "fiche-courrier.png"), fullPage: true });
    }
    expect(requests).toEqual([
      { method: "PUT", path: resource + "/keywords", body: { expected_row_version: 2, keywords: ["budget", "planification"] } },
      { method: "POST", path: resource + "/links", body: { expected_row_version: 3, target_reference: "ARR-RECETTE-2", relation: "FOLLOW_UP_TO" } },
    ]);
    roles = ["CASE_OFFICER"];
    await page.reload();
    await expect(page.getByRole("button", { name: "Enregistrer les mots-clés" })).toHaveCount(0);
    await expect(page.getByRole("button", { name: "Lier les courriers" })).toHaveCount(0);
  } finally {
    server.close();
    server.closeAllConnections();
  }
});
