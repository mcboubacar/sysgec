import { createHash } from "node:crypto";
import { createServer } from "node:http";
import { once } from "node:events";
import { expect, test } from "@playwright/test";
import { EncryptJWT } from "jose";

test.use({ trace: "off", screenshot: "off", video: "off" });

test("un courrier clôturé ouvre un nouvel entrant lié dans le même enregistrement", async ({ page, baseURL }) => {
  const api = process.env.SYSGEC_INTERNAL_API_URL;
  const secret = process.env.PLAYWRIGHT_INCOMING_SECRET;
  test.skip(!secret, "Serveur Next isolé et API simulée requis");
  if (!secret || secret !== process.env.SYSGEC_SESSION_SECRET || secret.length < 32 ||
      !baseURL?.startsWith("http://127.0.0.1:") || !api?.match(/^http:\/\/127\.0\.0\.1:\d+$/)) {
    throw new Error("Configuration de recette isolée incorrecte");
  }
  test.setTimeout(90_000);
  const sourceId = "22222222-2222-4222-8222-222222222222";
  const newId = "33333333-3333-4333-8333-333333333333";
  const source = {
    id: sourceId, reference: "ARR-RECETTE-CLOTURE", subject: "Dossier initial", summary: null,
    received_at: "2026-12-30T09:00:00Z", priority: "NORMAL", confidentiality: "RESTRICTED",
    status: "CLOSED_WITHOUT_REPLY", archive_status: "ARCHIVED", row_version: 3,
    sender: { contact: { name: "Organisme fictif", organization: "Service témoin", email: null } },
  };
  const created = { ...source, id: newId, reference: "ARR-RECETTE-SUIVI", status: "REGISTERED",
    archive_status: "ACTIVE", row_version: 2 };
  let payload: Record<string, unknown> | null = null;
  const server = createServer(async (req, res) => {
    res.setHeader("Content-Type", "application/json");
    if (req.url === "/api/v1/incoming" && req.method === "POST") {
      let body = "";
      for await (const chunk of req) body += chunk;
      payload = JSON.parse(body) as Record<string, unknown>;
      res.statusCode = 201;
      res.end(JSON.stringify(created));
    } else if (req.url === "/api/v1/me") {
      res.end(JSON.stringify({ roles: ["MAIL_OFFICE", "CLEARANCE_RESTRICTED"], access: { incoming: true },
        display_name: "Recette", unit_ids: [] }));
    } else if (req.url === "/api/v1/organization/units") {
      res.end("[]");
    } else if (req.url === `/api/v1/correspondences/${sourceId}`) {
      res.end(JSON.stringify(source));
    } else if (req.url === `/api/v1/correspondences/${newId}`) {
      res.end(JSON.stringify(created));
    } else if (req.url === `/api/v1/correspondences/${newId}/links`) {
      res.end(JSON.stringify([{ correspondence_id: sourceId, reference: source.reference,
        subject: source.subject, correspondence_type: "INCOMING", relation: "FOLLOW_UP_TO",
        direction: "source_to_target", archived: true }]));
    } else {
      res.end("[]");
    }
  });
  server.listen(Number(new URL(api).port), "127.0.0.1");
  await once(server, "listening");
  try {
    const cookie = await new EncryptJWT({ accessToken: "test" })
      .setProtectedHeader({ alg: "dir", enc: "A256GCM" }).setExpirationTime("3m")
      .encrypt(createHash("sha256").update(secret).digest());
    await page.context().addCookies([{ name: "sysgec_session", value: cookie, url: baseURL }]);
    await page.goto(`/registre/${sourceId}`);
    await page.getByRole("link", { name: "Enregistrer un courrier complémentaire" }).click();
    await expect(page.getByRole("heading", { name: "Enregistrer un courrier complémentaire" })).toBeVisible();
    await expect(page.getByLabel("Objet")).toHaveValue("Suivi : Dossier initial");
    await expect(page.getByLabel("Expéditeur", { exact: true })).toHaveValue("Organisme fictif");
    await expect(page.getByLabel("Confidentialité")).toHaveValue("RESTRICTED");
    await expect(page.getByLabel("Confidentialité").getByRole("option", { name: "Normale" })).toHaveCount(0);
    await page.getByLabel("Date de réception").fill("2026-12-30T11:00");
    await page.getByRole("button", { name: "Enregistrer le courrier" }).click();
    await page.waitForURL(`**/registre/${newId}?ok=suivi`);
    await expect(page.getByText("Nouveau courrier enregistré et lié au dossier clôturé.")).toBeVisible();
    await expect(page.getByRole("region", { name: "Courriers liés" }).getByRole("link", { name: source.reference })).toBeVisible();
    expect(payload).toMatchObject({ follow_up_to_id: sourceId, confidentiality: "RESTRICTED",
      sender: { name: "Organisme fictif" } });
  } finally {
    server.close();
    server.closeAllConnections();
  }
});
