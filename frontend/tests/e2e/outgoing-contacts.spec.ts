import { createHash } from "node:crypto";
import { createServer } from "node:http";
import { once } from "node:events";
import { expect, test } from "@playwright/test";
import { EncryptJWT } from "jose";

test.use({ trace: "off", screenshot: "off", video: "off" });

test("le départ transmet plusieurs destinataires et les copies à l’API", async ({ page, baseURL }) => {
  const api = process.env.SYSGEC_INTERNAL_API_URL;
  const secret = process.env.PLAYWRIGHT_INCOMING_SECRET;
  test.skip(!secret, "Serveur Next isolé avec une session fictive requis");
  if (!secret || secret !== process.env.SYSGEC_SESSION_SECRET || secret.length < 32 ||
      !baseURL?.startsWith("http://127.0.0.1:") || !api?.match(/^http:\/\/127\.0\.0\.1:\d+$/)) {
    throw new Error("Configuration de recette isolée incorrecte");
  }
  test.setTimeout(90_000);
  let payload: Record<string, unknown> | null = null;
  const server = createServer(async (req, res) => {
    res.setHeader("Content-Type", "application/json");
    if (req.url === "/api/v1/me") {
      res.end(JSON.stringify({ user_id: "11111111-1111-4111-8111-111111111111", can_create_outgoing: true,
        roles: ["MAIL_OFFICE"], access: { outgoing: true }, display_name: "Recette", unit_ids: [] }));
    } else if (req.url === "/api/v1/outgoing" && req.method === "POST") {
      let body = "";
      for await (const chunk of req) body += chunk;
      payload = JSON.parse(body);
      res.statusCode = 201;
      res.end(JSON.stringify({ id: "22222222-2222-4222-8222-222222222222" }));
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
    await page.goto("/sortant/nouveau");
    await page.getByLabel("Objet").fill("Note collective");
    await page.getByLabel("Date du courrier").fill("2026-12-26T10:00");
    await page.getByLabel("Destinataire", { exact: true }).fill("Direction A");
    await page.getByLabel("Projet de courrier").fill("Projet collectif");
    await page.getByRole("button", { name: "Ajouter un destinataire" }).click();
    await page.getByLabel("Destinataire supplémentaire 1").fill("Direction B");
    await page.getByRole("button", { name: "Ajouter une copie" }).click();
    await page.getByLabel("Copie 1").fill("Direction C");
    await page.getByRole("button", { name: "Créer le projet", exact: true }).click();
    await page.waitForURL("**/sortant?created=1");
    expect(payload).toMatchObject({
      recipients: [{ name: "Direction A" }, { name: "Direction B" }],
      copies: [{ name: "Direction C" }],
    });
  } finally {
    server.close();
    server.closeAllConnections();
  }
});
