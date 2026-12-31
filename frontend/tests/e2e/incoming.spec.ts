import { createHash } from "node:crypto";
import { createServer } from "node:http";
import { once } from "node:events";
import { expect, test } from "@playwright/test";
import { EncryptJWT } from "jose";

// Le serveur Next de recette et cette doublure locale utilisent une clé jetable commune.
test.use({ trace: "off", screenshot: "off", video: "off" });
test("arrivée, copie, régularisation et classement dans le navigateur", async ({ page, baseURL }) => {
  const api = process.env.SYSGEC_INTERNAL_API_URL;
  const secret = process.env.PLAYWRIGHT_INCOMING_SECRET;
  test.skip(!secret, "Serveur Next isolé avec une session fictive requis");
  if (!secret || secret !== process.env.SYSGEC_SESSION_SECRET || secret.length < 32 ||
      !baseURL?.startsWith("http://127.0.0.1:") || !api?.match(/^http:\/\/127\.0\.0\.1:\d+$/)) {
    throw new Error("Configuration de recette isolée incorrecte");
  }
  test.setTimeout(90000);
  const requests: { path: string; body: Record<string, string> }[] = [];
  const unit = "11111111-1111-4111-8111-111111111111";
  const id = "22222222-2222-4222-8222-222222222222";
  const agent = "33333333-3333-4333-8333-333333333333";
  const resource = "/api/v1/correspondences/" + id;
  const item = {
    id, reference: "ARR-TEST", subject: "Test", received_at: "2026-12-26T11:00:00Z",
    priority: "NORMAL", confidentiality: "NORMAL", row_version: 2, status: "PENDING_ROUTING",
    needs_routing_repair: false, can_handle: false, archive_status: "ACTIVE",
  };
  const server = createServer(async (req, res) => {
    res.setHeader("Content-Type", "application/json");
    const path = req.url ?? "";
    if (req.method === "POST") {
      let text = "";
      for await (const chunk of req) text += chunk;
      requests.push({ path, body: JSON.parse(text) });
      res.statusCode = 201;
      res.end("{}");
    } else if (path === "/api/v1/me") {
      res.end(JSON.stringify({ roles: ["MAIL_OFFICE", "ROUTING_AUTHORITY", "CLEARANCE_HIGHLY_CONFIDENTIAL"], access: {},
        organizational_unit_id: unit, display_name: "Recette", unit_ids: [unit] }));
    } else if (path === "/api/v1/organization/units") {
      res.end(JSON.stringify([{ id: unit, name: "Direction", code: "DT" }]));
    } else if (path === resource + "/eligible-assignees?unit_id=" + unit) {
      res.end(JSON.stringify([{ id: agent, display_name: "Agent habilité", organizational_unit_id: unit }]));
    } else res.end(JSON.stringify(path === resource ? item : []));
  });
  server.listen(Number(new URL(api).port), "127.0.0.1");
  await once(server, "listening");
  try {
    const value = await new EncryptJWT({ accessToken: "test" })
      .setProtectedHeader({ alg: "dir", enc: "A256GCM" }).setExpirationTime("3m")
      .encrypt(createHash("sha256").update(secret).digest());
    await page.context().addCookies([{ name: "sysgec_session", value, url: baseURL }]);
    await page.goto("/registre/nouveau");
    for (const [key, values] of Object.entries({
      priority: ["NORMAL", "HIGH", "URGENT"],
      confidentiality: ["NORMAL", "RESTRICTED", "CONFIDENTIAL", "HIGHLY_CONFIDENTIAL"],
    })) {
      const options = page.locator('select[name="' + key + '"] option');
      await expect(options).toHaveCount(values.length);
      expect(await options.evaluateAll(nodes => nodes.map(n => n.getAttribute("value")))).toEqual(values);
    }
    await page.getByLabel("Confidentialité").selectOption("HIGHLY_CONFIDENTIAL");
    await page.getByLabel("Priorité").selectOption("URGENT");
    await page.getByLabel("Objet").fill("Demande");
    await page.getByLabel("Date de réception").fill("2026-12-26T11:00");
    await page.getByLabel("Expéditeur", { exact: true }).fill("Service");
    await page.getByRole("button", { name: "Enregistrer le courrier" }).click();
    await page.waitForURL("**/registre?created=1");
    expect(requests[0]).toMatchObject({ path: "/api/v1/incoming",
      body: {priority: "URGENT", confidentiality: "HIGHLY_CONFIDENTIAL"} });
    const open = () => page.goto("/registre/" + id);
    await open();
    await page.getByLabel("Structure destinataire").selectOption(unit);
    await page.getByLabel("Objet de la transmission").selectOption("INFORMATION");
    await page.getByRole("button", {name: "Ventiler le courrier"}).click();
    await expect(page.getByRole("main").getByRole("status")).toContainText("Copie transmise");
    expect(requests[1]).toMatchObject({ path: resource + "/assign-copy", body: {purpose: "INFORMATION"} });
    item.status = "ASSIGNED";
    item.needs_routing_repair = true;
    await open();
    await expect(page.getByRole("option", {name: /information/i})).toHaveCount(0);
    await page.getByLabel("Structure destinataire").selectOption(unit);
    await page.getByRole("button", {name: "Régulariser pour action"}).click();
    await page.waitForURL(/ok=1$/);
    expect(requests[2]).toMatchObject({ path: resource + "/assign", body: {purpose: "ACTION"} });
    item.status = "IN_PROGRESS";
    item.needs_routing_repair = false;
    item.can_handle = true;
    await open();
    await page.getByLabel("Motif").fill("    ");
    await page.getByRole("button", {name: "Classer sans réponse"}).click();
    await expect(page.getByRole("main").getByRole("alert")).toContainText("Saisissez un motif");
    expect(requests).toHaveLength(3);
    item.status = "CLOSED_WITHOUT_REPLY";
    item.can_handle = false;
    await open();
    await expect(page.getByLabel(/Motif exceptionnel/)).toHaveAttribute("required", "");
    await page.getByLabel(/Motif exceptionnel/).fill(" Reprise papier ");
    await page.getByLabel("Règle de conservation").fill("10 ans");
    await page.getByRole("button", {name: "Archiver le courrier"}).click();
    await page.waitForURL(/ok=1$/);
    expect(requests[3]).toMatchObject({path: resource + "/archive", body: {missing_document_reason: "Reprise papier"}});
    item.confidentiality = "CONFIDENTIAL";
    item.status = "PENDING_ROUTING";
    await open();
    await expect(page.getByLabel("Agent habilité destinataire")).toBeDisabled();
    await page.getByLabel("Structure destinataire").selectOption(unit);
    await page.getByLabel("Agent habilité destinataire").selectOption(agent);
    await page.getByRole("button", {name: "Ventiler le courrier"}).click();
    await page.waitForURL(/ok=1$/);
    expect(requests[4]).toMatchObject({
      path: resource + "/assign", body: {assigned_user_id: agent, organizational_unit_id: unit},
    });
  } finally {
    server.close();
    server.closeAllConnections();
  }
});
