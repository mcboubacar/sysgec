import { test, expect, type Page } from "@playwright/test";

const username = process.env.PLAYWRIGHT_OIDC_USERNAME;
const password = process.env.PLAYWRIGHT_OIDC_PASSWORD;
const scopedUsername = process.env.PLAYWRIGHT_OIDC_SCOPED_USERNAME;
const scopedPassword = process.env.PLAYWRIGHT_OIDC_SCOPED_PASSWORD;
const confidentialId = process.env.PLAYWRIGHT_HISTORY_CONFIDENTIAL_ID;
const outsideScopeId = process.env.PLAYWRIGHT_HISTORY_OUTSIDE_SCOPE_ID;
const outgoingConfidential = process.env.PLAYWRIGHT_OUTGOING_HISTORY_CONFIDENTIAL_REFERENCE;
const outgoingOutsideScope = process.env.PLAYWRIGHT_OUTGOING_HISTORY_OUTSIDE_SCOPE_REFERENCE;
const technicalUsername = process.env.PLAYWRIGHT_OIDC_TECHNICAL_USERNAME;
const technicalPassword = process.env.PLAYWRIGHT_OIDC_TECHNICAL_PASSWORD;
const paginationPrefix = process.env.PLAYWRIGHT_NOTIFICATIONS_PAGINATION_PREFIX;
const firstTaskReference = process.env.PLAYWRIGHT_TASKS_FIRST_REFERENCE;
const contributionReference = process.env.PLAYWRIGHT_TASKS_CONTRIBUTION_REFERENCE;
const hiddenTaskReference = process.env.PLAYWRIGHT_TASKS_HIDDEN_REFERENCE;
const actionableContribution = process.env.PLAYWRIGHT_CONTRIBUTION_REFERENCE;
const outsideContributionId = process.env.PLAYWRIGHT_CONTRIBUTION_OUTSIDE_SCOPE_ID;
const managerUsername = process.env.PLAYWRIGHT_OIDC_MANAGER_USERNAME;
const managerPassword = process.env.PLAYWRIGHT_OIDC_MANAGER_PASSWORD;
const requestIncomingId = process.env.PLAYWRIGHT_REQUEST_INCOMING_ID;
const requestTargetUnit = process.env.PLAYWRIGHT_REQUEST_TARGET_UNIT_LABEL;

async function completeKeycloakLogin(page: Page, username: string, password: string) {
  await page.getByLabel(/username or email/i).fill(username);
  await page.locator("input#password").fill(password);
  await page.getByRole("button", { name: /sign in|connexion/i }).click();
}

test("la navigation ouvre la recherche par métadonnées et par OCR", async ({ page }) => {
  test.skip(!username || !password, "Compte bureau du courrier de recette requis");
  await page.goto("/");
  await page.getByRole("link", { name: "Se connecter" }).click();
  await completeKeycloakLogin(page, username!, password!);
  await page.getByRole("complementary", { name: "Navigation principale" }).getByRole("link", { name: "Recherche", exact: true }).click();
  await expect(page.getByRole("search")).toBeVisible();
  await expect(page.getByLabel("Champ recherché")).toHaveValue("all");
  await page.getByLabel("Champ recherché").selectOption("metadata");
  await page.getByLabel("Mot ou expression").fill("Dossier");
  await page.getByRole("search").getByRole("button", { name: "Rechercher" }).click();
  await expect(page).toHaveURL(/mode=metadata/);
  await expect(page.getByRole("heading", { name: /^(Aucun résultat|Résultats · page 1)$/ })).toBeVisible();
  await page.getByLabel("Champ recherché").selectOption("documents");
  await page.getByRole("search").getByRole("button", { name: "Rechercher" }).click();
  await expect(page).toHaveURL(/mode=documents/);
  await expect(page.getByRole("heading", { name: /^(Aucun résultat|Résultats · page 1)$/ })).toBeVisible();
});

test("la recherche est refusée à un administrateur fonctionnel sans rôle métier", async ({ page }) => {
  const admin = process.env.PLAYWRIGHT_OIDC_FUNCTIONAL_USERNAME;
  const adminPassword = process.env.PLAYWRIGHT_OIDC_FUNCTIONAL_PASSWORD;
  test.skip(!admin || !adminPassword, "Compte administrateur fonctionnel de recette requis");
  await page.goto("/connexion");
  await page.getByRole("link", { name: "Se connecter" }).click();
  await completeKeycloakLogin(page, admin!, adminPassword!);
  await expect(page.getByRole("link", { name: "Administration", exact: true })).toBeVisible();
  await expect(page.locator('a[href="/recherche"]')).toHaveCount(0);
  await page.goto("/recherche?mode=documents&q=recette");
  await expect(page.getByRole("heading", { name: "Accès à la recherche refusé" })).toBeVisible();
  await expect(page.getByRole("search")).toHaveCount(0);
});

test("les recherches par fiche et contenu respectent les deux unités", async ({ browser, baseURL }) => {
  const fixtures = [
    { username: scopedUsername, password: scopedPassword, reference: process.env.PLAYWRIGHT_SCAN_REFERENCE,
      keyword: process.env.PLAYWRIGHT_SCAN_KEYWORD, term: process.env.PLAYWRIGHT_SCAN_TERM },
    { username: process.env.PLAYWRIGHT_OTHER_USERNAME, password: process.env.PLAYWRIGHT_OTHER_PASSWORD,
      reference: process.env.PLAYWRIGHT_PDF_REFERENCE, keyword: process.env.PLAYWRIGHT_PDF_KEYWORD, term: process.env.PLAYWRIGHT_PDF_TERM },
  ];
  test.skip(fixtures.some((fixture) => Object.values(fixture).some((v) => !v)), "Deux agents et deux arrivées indexées de recette requis");
  test.setTimeout(180_000);
  const urls: string[] = [];
  const contexts = await Promise.all(fixtures.map(() => browser.newContext({ baseURL })));
  try {
    const pages = await Promise.all(contexts.map((context) => context.newPage()));
    for (const [index, page] of pages.entries()) {
      const own = fixtures[index];
      const other = fixtures[1 - index];
      await page.goto("/recherche");
      await page.getByRole("link", { name: "Se connecter" }).click();
      await completeKeycloakLogin(page, own.username!, own.password!);
      const form = page.getByRole("search");
      async function search(mode: string, query: string, expected?: string) {
        await form.getByRole("combobox").selectOption(mode);
        await form.getByRole("searchbox").fill(query);
        await form.getByRole("button", { name: "Rechercher" }).click();
        await expect(page).toHaveURL((url) => url.searchParams.get("q") === query && url.searchParams.get("mode") === mode);
        if (expected) {
          await expect(page.getByRole("row")).toHaveCount(2);
          await expect(page.getByRole("link", { name: expected, exact: true })).toBeVisible();
        } else {
          await expect(page.getByRole("heading", { name: "Aucun résultat" })).toBeVisible();
          await expect(page.getByRole("table")).toHaveCount(0);
        }
      }
      await search("metadata", own.reference!, own.reference);
      await search("metadata", own.keyword!, own.reference);
      await search("documents", own.keyword!);
      await search("metadata", own.term!);
      await search("metadata", other.keyword!);
      await search("documents", other.term!);
      await search("all", other.term!);
      await search("all", own.term!, own.reference);
      await search("documents", own.term!, own.reference);
      await page.getByRole("link", { name: own.reference!, exact: true }).click();
      await expect(page.getByRole("heading", { name: own.reference!, exact: true })).toBeVisible();
      urls.push(page.url());
    }
    for (const [index, page] of pages.entries()) {
      await page.goto(urls[1 - index]);
      await expect(page.getByRole("heading", { name: "Accès au courrier refusé" })).toBeVisible();
      await expect(page.getByText(fixtures[1 - index].keyword!, { exact: false })).toHaveCount(0);
    }
  } finally {
    await Promise.all(contexts.map((context) => context.close()));
  }
});

test("se connecte via Keycloak, ouvre le registre puis se déconnecte", async ({ page, context, baseURL }) => {
  test.skip(!username || !password, "PLAYWRIGHT_OIDC_USERNAME/PASSWORD non fournis");
  await page.route("http://keycloak:8080/**", (route) => route.continue({
    url: route.request().url().replace("http://keycloak:8080", "http://localhost:8080"),
  }));
  await page.goto("/registre");
  await page.getByRole("link", { name: "Se connecter" }).click();
  await completeKeycloakLogin(page, username!, password!);

  await expect(page).toHaveURL(/\/registre$/);
  await expect.poll(async () => (await context.cookies()).some((cookie) => cookie.name === "sysgec_session")).toBe(true);
  await expect(page.getByRole("heading", { name: "Courrier entrant" })).toBeVisible();
  await expect(page.getByText("Connectez-vous pour ouvrir le registre")).not.toBeVisible();
  await page.goto("/api/auth/logout");
  await expect.poll(() => {
    const { origin, pathname } = new URL(page.url());
    return origin + pathname;
  }).toBe(new URL("/connexion", baseURL).href);
  await expect.poll(async () => (await context.cookies()).some((cookie) => cookie.name === "sysgec_session")).toBe(false);
});

test("affiche et pagine la chronologie avec le rôle bureau du courrier", async ({ page }) => {
  test.skip(!username || !password || !confidentialId, "Compte bureau du courrier et courrier confidentiel requis");
  await page.goto(`/registre/${confidentialId}`);
  await page.getByRole("link", { name: "Se connecter" }).click();
  await completeKeycloakLogin(page, username!, password!);

  const history = page.getByRole("region", { name: "Chronologie du courrier" });
  const events = history.getByRole("listitem");
  await expect(events).toHaveCount(20);
  await expect(events.first()).toContainText("Courrier enregistré");
  await expect(events.first().locator("time")).toHaveAttribute("datetime", /T/);
  await history.getByRole("link", { name: "Événements suivants" }).click();
  await expect(history.getByText("Page 2")).toBeVisible();
  await expect(events.first()).not.toContainText("Courrier enregistré");
  await history.getByRole("link", { name: "Événements précédents" }).click();
  await expect(events.first()).toContainText("Courrier enregistré");
});

test("refuse les fiches entrantes confidentielle et hors périmètre", async ({ page }) => {
  test.skip(!scopedUsername || !scopedPassword || !confidentialId || !outsideScopeId, "Compte agent et deux courriers de test requis");
  await page.goto(`/registre/${confidentialId}`);
  await page.getByRole("link", { name: "Se connecter" }).click();
  await completeKeycloakLogin(page, scopedUsername!, scopedPassword!);

  const history = page.getByRole("region", { name: "Chronologie du courrier" });
  await expect(page.getByRole("heading", { name: "Accès au courrier refusé" })).toBeVisible();
  await expect(history).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Se connecter" })).toHaveCount(0);

  await page.goto(`/registre/${outsideScopeId}`);
  await expect(page.getByRole("heading", { name: "Accès au courrier refusé" })).toBeVisible();
  await expect(history).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Se connecter" })).toHaveCount(0);
});

test("affiche la chronologie paginée dans le dossier du courrier départ", async ({ page }) => {
  test.skip(!username || !password || !outgoingConfidential, "Compte bureau du courrier et départ confidentiel requis");
  await page.goto("/api/auth/login?returnTo=/sortant");
  await completeKeycloakLogin(page, username!, password!);

  const row = page.getByRole("row").filter({
    has: page.getByText(outgoingConfidential!, { exact: true }),
  });
  const history = row.getByRole("region", { name: "Chronologie du courrier" });
  await expect(history).toHaveCount(0);
  await row.getByRole("link", { name: "Plus d'infos" }).click();
  await row.getByRole("link", { name: "Consulter la chronologie" }).click();

  const events = history.getByRole("listitem");
  await expect(events).toHaveCount(20);
  await expect(events.first()).toContainText("Création du projet");
  await expect(events.nth(1)).toContainText("Soumission pour approbation");
  await expect(events.nth(1)).not.toContainText("De Projet à En attente d’approbation");
  await history.getByRole("link", { name: "Événements suivants" }).click();
  await expect(history.getByText("Page 2")).toBeVisible();
  await page.reload();
  await expect(history.getByText("Page 2")).toBeVisible();
  await history.getByRole("link", { name: "Événements précédents" }).click();
  await expect(events.first()).toContainText("Création du projet");
});

test("affiche les registres personnels et refuse un départ hors périmètre", async ({ page }) => {
  const own = process.env.PLAYWRIGHT_PERSONAL_OUTGOING_REFERENCE;
  const reply = process.env.PLAYWRIGHT_PERSONAL_REPLY_REFERENCE;
  const excludedId = process.env.PLAYWRIGHT_PERSONAL_EXCLUDED_OUTGOING_ID;
  test.skip(!scopedUsername || !scopedPassword || !outgoingConfidential || !outgoingOutsideScope
    || !firstTaskReference || !outsideScopeId || !own || !reply || !excludedId, "Jeu de recette des registres personnels requis");
  await page.goto("/api/auth/login?returnTo=/sortant");
  await completeKeycloakLogin(page, scopedUsername!, scopedPassword!);
  await expect(page.getByText(own!, { exact: true })).toBeVisible();
  await expect(page.getByText(reply!, { exact: true })).toHaveCount(0);
  for (const reference of [outgoingConfidential!, outgoingOutsideScope!]) {
    await expect(page.getByText(reference, { exact: true })).toHaveCount(0);
  }
  await page.goto(`/sortant?ouvrir=1&courrier=${excludedId}`);
  await expect(page.getByRole("heading", { name: "Accès au courrier sortant refusé" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Se connecter" })).toHaveCount(0);

  await page.goto("/registre");
  const incoming = page.getByRole("link", { name: firstTaskReference, exact: true });
  await expect(incoming).toBeVisible();
  await expect(page.locator(`a[href="/registre/${outsideScopeId}"]`)).toHaveCount(0);
  await incoming.click();
  await expect(page.getByRole("heading", { name: firstTaskReference, exact: true })).toBeVisible();
});

test("affiche les tâches autorisées, leurs échéances et la pagination", async ({ page }) => {
  test.skip(
    !scopedUsername || !scopedPassword || !firstTaskReference || !contributionReference || !hiddenTaskReference,
    "Compte agent et affectations de test requis",
  );
  await page.goto("/bannettes");
  await page.getByRole("link", { name: "Se connecter" }).click();
  await completeKeycloakLogin(page, scopedUsername!, scopedPassword!);
  await expect(page).toHaveURL(/\/bannettes$/);

  const table = page.getByRole("table", { name: "Dossiers en attente d’intervention" });
  const rows = table.locator("tbody tr");
  await expect(rows).toHaveCount(20);
  await expect(rows.first().getByRole("link", { name: firstTaskReference, exact: true })).toHaveAttribute("href", /^\/registre\//);
  await expect(rows.first().locator("time")).toHaveAttribute("datetime", /T/);
  const contribution = rows.filter({ has: page.getByRole("cell", { name: contributionReference, exact: true }) });
  await expect(contribution.getByRole("cell", { name: "Contribution", exact: true })).toBeVisible();
  await expect(table.getByText(hiddenTaskReference!, { exact: true })).toHaveCount(0);

  await page.getByRole("link", { name: "Tâches suivantes" }).click();
  await expect(page.getByText("Page 2", { exact: true })).toBeVisible();
  await expect(table.getByText(firstTaskReference!, { exact: true })).toHaveCount(0);
  await expect(table.getByText(hiddenTaskReference!, { exact: true })).toHaveCount(0);
  await page.getByRole("link", { name: "Tâches précédentes" }).click();
  await expect(rows.first().getByText(firstTaskReference!, { exact: true })).toBeVisible();
});

test("refuse les bannettes à un administrateur technique authentifié", async ({ page, context }) => {
  test.skip(!technicalUsername || !technicalPassword, "Compte administrateur technique requis");
  await page.goto("/bannettes");
  await page.getByRole("link", { name: "Se connecter" }).click();
  await completeKeycloakLogin(page, technicalUsername!, technicalPassword!);
  await expect(page).toHaveURL(/\/bannettes$/);
  await expect.poll(async () => (await context.cookies()).some((cookie) => cookie.name === "sysgec_session")).toBe(true);
  await expect(page.getByRole("heading", { name: "Accès aux courriers à traiter refusé" })).toBeVisible();
  await expect(page.getByRole("table")).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Se connecter" })).toHaveCount(0);
});

test("ouvre et transmet la contribution de son unité et refuse une demande hors périmètre", async ({ page }) => {
  test.skip(!scopedUsername || !scopedPassword || !actionableContribution || !outsideContributionId, "Compte agent et deux demandes de contribution requis");
  await page.goto("/bannettes");
  await page.getByRole("link", { name: "Se connecter" }).click();
  await completeKeycloakLogin(page, scopedUsername!, scopedPassword!);

  await page.goto(`/bannettes/contributions/${outsideContributionId}`);
  await expect(page.getByRole("heading", { name: "Demande de contribution inaccessible" })).toBeVisible();
  await expect(page.getByLabel("Votre réponse")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Transmettre la contribution" })).toHaveCount(0);

  await page.getByRole("link", { name: /Mes courriers à traiter/ }).click();
  const task = page.getByRole("link", { name: actionableContribution, exact: true });
  await task.click();
  await expect(page.getByRole("heading", { name: "Demande de contribution", exact: true })).toBeVisible();
  const contributionPath = new URL(page.url()).pathname;
  await expect(page.getByRole("heading", { name: "Contribution attendue" })).toBeVisible();
  await expect(page.getByText("Contribuer à la recette.", { exact: true })).toBeVisible();
  await page.getByLabel("Votre réponse").fill("Contribution fictive transmise par Playwright.");
  await page.getByRole("button", { name: "Transmettre la contribution" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Contribution transmise." })).toBeVisible();
  await expect(task).toHaveCount(0);
  await page.goto(contributionPath);
  await expect(page.getByRole("heading", { name: "Demande de contribution inaccessible" })).toBeVisible();
  await expect(page.getByText("Contribuer à la recette.", { exact: true })).toHaveCount(0);
});

test("le bureau du courrier consulte la fiche sans pouvoir demander une contribution", async ({ page }) => {
  test.skip(!username || !password || !requestIncomingId, "Compte bureau du courrier et fiche de recette requis");
  await page.goto(`/registre/${requestIncomingId}`);
  await page.getByRole("link", { name: "Se connecter" }).click();
  await completeKeycloakLogin(page, username!, password!);
  await expect(page.getByRole("region", { name: "Chronologie du courrier" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Demander une contribution" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Transmettre la demande" })).toHaveCount(0);
});

test("le filtre Non lues conserve les droits et retire une notification marquée comme lue", async ({ page, browser, baseURL }) => {
  test.skip(
    !managerUsername || !managerPassword || !scopedUsername || !scopedPassword || !username || !password || !requestIncomingId || !requestTargetUnit,
    "Responsable, contributeur, bureau du courrier, fiche et unité de recette requis",
  );
  const incomingPath = `/registre/${requestIncomingId}`;
  await page.goto(incomingPath);
  await page.getByRole("link", { name: "Se connecter" }).click();
  await completeKeycloakLogin(page, managerUsername!, managerPassword!);

  const form = page.getByRole("region", { name: "Demander une contribution" });
  await expect(form).toBeVisible();
  const reference = await page.getByRole("heading", { level: 1 }).innerText();
  await form.getByLabel("Unité contributrice").selectOption({ label: requestTargetUnit! });
  await form.getByLabel("Contribution attendue").fill("Merci de confirmer la réception du dossier de recette.");
  await form.getByLabel(/Échéance facultative/).fill("2027-01-15");
  await form.getByRole("button", { name: "Transmettre la demande" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Demande de contribution transmise." })).toBeVisible();
  await expect(page.getByText("PENDING_CONTRIBUTION", { exact: true })).toBeVisible();
  await expect(form).toHaveCount(0);
  await page.goto("/bannettes");
  const responsibleTask = page.getByRole("row").filter({ has: page.getByRole("link", { name: reference, exact: true }) });
  await expect(responsibleTask).toHaveCount(0);

  const responseText = "L’unité contributrice confirme la réception du dossier de recette.";
  const notificationText = `Une contribution au courrier ${reference} a été transmise.`;
  const notification = page.getByRole("article").filter({ hasText: notificationText });
  await page.goto("/notifications");
  await expect(page.getByText(notificationText, { exact: true })).toHaveCount(0);
  const contributor = await browser.newContext({ baseURL });
  try {
    const contributionPage = await contributor.newPage();
    await contributionPage.goto(incomingPath);
    await contributionPage.getByRole("link", { name: "Se connecter" }).click();
    await completeKeycloakLogin(contributionPage, scopedUsername!, scopedPassword!);
    await expect(contributionPage.getByRole("heading", { name: "Accès au courrier refusé" })).toBeVisible();
    await contributionPage.goto("/bannettes");
    // La date de recette place la nouvelle tâche après les tâches préexistantes.
    const task = contributionPage.getByRole("link", { name: reference, exact: true });
    await contributionPage.getByRole("link", { name: "Tâches suivantes" }).click();
    await task.click();
    await expect(contributionPage.getByText("Merci de confirmer la réception du dossier de recette.", { exact: true })).toBeVisible();
    await expect(contributionPage.locator("time")).toHaveAttribute("datetime", /^2027-01-15T23:59:59/);
    await contributionPage.getByLabel("Votre réponse").fill(responseText);
    await contributionPage.getByRole("button", { name: "Transmettre la contribution" }).click();
    await expect(contributionPage.getByRole("status").filter({ hasText: "Contribution transmise." })).toBeVisible();
    await contributionPage.goto("/notifications");
    await expect(contributionPage.getByRole("heading", { name: "Notifications", exact: true })).toBeVisible();
    await expect(contributionPage.getByText(notificationText, { exact: true })).toHaveCount(0);
    await expect(contributionPage.getByRole("link", { name: "Ouvrir la fiche du courrier" })).toHaveCount(0);
    await contributionPage.getByRole("link", { name: "Non lues", exact: true }).click();
    await expect(contributionPage.getByRole("link", { name: "Non lues", exact: true })).toHaveAttribute("aria-current", "page");
    await expect(contributionPage.getByText(notificationText, { exact: true })).toHaveCount(0);

    await page.goto("/bannettes");
    await expect(responsibleTask.getByRole("cell", { name: "Traitement", exact: true })).toBeVisible();
    await page.goto("/notifications");
    await expect(notification.getByText("Non lue", { exact: true })).toBeVisible();
    const notificationId = await notification.locator('input[name="notification_id"]').inputValue();
    const contributorNotice = contributionPage.getByRole("article").filter({
      hasText: `Une contribution est demandée pour le courrier ${reference}.`,
    });
    await expect(contributorNotice.getByText("Non lue", { exact: true })).toBeVisible();
    await contributorNotice.locator('input[name="notification_id"]').evaluate(
      (input, id) => { (input as HTMLInputElement).value = id; },
      notificationId,
    );
    await contributorNotice.getByRole("button", { name: "Marquer comme lue" }).click();
    await expect(contributionPage.getByRole("alert").filter({ hasText: "Cette notification n’est pas accessible." })).toBeVisible();
    expect(new URL(contributionPage.url()).searchParams.get("unread_only")).toBe("true");
    await expect(contributorNotice.getByText("Non lue", { exact: true })).toBeVisible();

    await contributionPage.goto(incomingPath);
    await expect(contributionPage.getByRole("heading", { name: "Accès au courrier refusé" })).toBeVisible();
    await expect(contributionPage.getByText(responseText, { exact: true })).toHaveCount(0);
  } finally {
    await contributor.close();
  }

  await page.reload();
  await expect(notification).toHaveCount(1);
  await expect(notification.getByText("Contribution reçue", { exact: true })).toBeVisible();
  await expect(notification.getByText(responseText, { exact: true })).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Toutes", exact: true })).toHaveAttribute("aria-current", "page");
  await page.getByRole("link", { name: "Non lues", exact: true }).click();
  await expect(page.getByRole("link", { name: "Non lues", exact: true })).toHaveAttribute("aria-current", "page");
  await expect(notification.getByText("Non lue", { exact: true })).toBeVisible();
  await notification.getByRole("button", { name: "Marquer comme lue" }).click();
  await expect(notification).toHaveCount(0);
  expect(new URL(page.url()).searchParams.get("unread_only")).toBe("true");
  await page.reload();
  await expect(page.getByRole("link", { name: "Non lues", exact: true })).toHaveAttribute("aria-current", "page");
  await expect(notification).toHaveCount(0);
  await page.getByRole("link", { name: "Toutes", exact: true }).click();
  await expect(notification.getByText("Lue", { exact: true })).toBeVisible();
  await expect(notification.getByRole("button", { name: "Marquer comme lue" })).toHaveCount(0);

  const notificationLink = notification.getByRole("link", { name: "Ouvrir la fiche du courrier" });
  await expect(notificationLink).toHaveAttribute("href", incomingPath);
  await notificationLink.click();
  await expect(page).toHaveURL(new URL(incomingPath, baseURL).href);
  const responses = page.getByRole("region", { name: "Réponses aux contributions" });
  await expect(responses.getByText(responseText, { exact: true })).toBeVisible();
  await expect(responses.getByText(requestTargetUnit!.replace(/ \([^()]+\)$/, ""), { exact: true })).toBeVisible();
  await expect(responses.locator("time")).toHaveAttribute("datetime", /T/);

  const mailOffice = await browser.newContext({ baseURL });
  try {
    const clerkPage = await mailOffice.newPage();
    await clerkPage.goto(incomingPath);
    await clerkPage.getByRole("link", { name: "Se connecter" }).click();
    await completeKeycloakLogin(clerkPage, username!, password!);
    await expect(clerkPage.getByRole("heading", { name: reference, exact: true })).toBeVisible();
    await expect(clerkPage.getByRole("region", { name: "Réponses aux contributions" })).toHaveCount(0);
    await expect(clerkPage.getByText(responseText, { exact: true })).toHaveCount(0);
    await clerkPage.goto("/notifications");
    await expect(clerkPage.getByRole("heading", { name: "Notifications", exact: true })).toBeVisible();
    await expect(clerkPage.getByText(notificationText, { exact: true })).toHaveCount(0);
    await expect(clerkPage.getByRole("link", { name: "Ouvrir la fiche du courrier" })).toHaveCount(0);
    await clerkPage.getByRole("link", { name: "Non lues", exact: true }).click();
    await expect(clerkPage.getByRole("heading", { name: "Aucune notification non lue" })).toBeVisible();
    await expect(clerkPage.getByText(notificationText, { exact: true })).toHaveCount(0);
  } finally {
    await mailOffice.close();
  }
});

test("pagine les notifications personnelles en conservant le filtre Non lues", async ({ page, browser, baseURL }) => {
  test.skip(
    !technicalUsername || !technicalPassword || !scopedUsername || !scopedPassword || !paginationPrefix,
    "Deux comptes et les notifications de pagination sont requis",
  );
  await page.goto("/notifications");
  await page.getByRole("link", { name: "Se connecter" }).click();
  await completeKeycloakLogin(page, technicalUsername!, technicalPassword!);

  const cards = page.getByRole("article");
  const pagination = page.getByRole("navigation", { name: "Pages des notifications" });
  const next = pagination.getByRole("link", { name: "Page suivante" });
  await expect(cards).toHaveCount(20);
  await expect(cards.first()).toContainText(`${paginationPrefix} 01`);
  await next.click();
  await expect(pagination.getByText("Page 2", { exact: true })).toBeVisible();
  await expect(cards.first()).toContainText(`${paginationPrefix} 21`);
  await next.click();
  await expect(pagination.getByText("Page 3", { exact: true })).toBeVisible();
  await expect(cards.last()).toContainText(`${paginationPrefix} 53`);
  await expect(next).toHaveCount(0);

  const unread = page.getByRole("link", { name: "Non lues", exact: true });
  await unread.click();
  await expect(pagination.getByText("Page 1", { exact: true })).toBeVisible();
  await next.click();
  await expect(pagination.getByText("Page 2", { exact: true })).toBeVisible();
  await expect(unread).toHaveAttribute("aria-current", "page");
  await pagination.getByRole("link", { name: "Page précédente" }).click();
  await expect(pagination.getByText("Page 1", { exact: true })).toBeVisible();
  await expect(unread).toHaveAttribute("aria-current", "page");
  await next.click();
  await expect(pagination.getByText("Page 2", { exact: true })).toBeVisible();
  await next.click();
  await expect(pagination.getByText("Page 3", { exact: true })).toBeVisible();
  await expect(cards).toHaveCount(1);
  await expect(cards.first()).toContainText(`${paginationPrefix} 41`);
  await page.reload();
  await expect(unread).toHaveAttribute("aria-current", "page");
  await expect(pagination.getByText("Page 3", { exact: true })).toBeVisible();

  const otherAccount = await browser.newContext({ baseURL });
  try {
    const otherPage = await otherAccount.newPage();
    await otherPage.goto("/notifications?unread_only=true&page=3");
    await otherPage.getByRole("link", { name: "Se connecter" }).click();
    await completeKeycloakLogin(otherPage, scopedUsername!, scopedPassword!);
    await expect(otherPage).toHaveURL(/\/notifications\?unread_only=true&page=3$/);
    await expect(otherPage.getByRole("heading", { name: "Aucune notification sur cette page" })).toBeVisible();
    await expect(otherPage.getByRole("article")).toHaveCount(0);
  } finally {
    await otherAccount.close();
  }

  await cards.first().getByRole("button", { name: "Marquer comme lue" }).click();
  await expect(pagination.getByText("Page 2", { exact: true })).toBeVisible();
  await expect(unread).toHaveAttribute("aria-current", "page");
  await expect(cards).toHaveCount(20);
  await expect(next).toHaveCount(0);
  await expect(page.getByText(`${paginationPrefix} 41`, { exact: true })).toHaveCount(0);
});

test("un administrateur fonctionnel reçoit des refus explicites et gère les unités", async ({ page }) => {
  const admin = process.env.PLAYWRIGHT_OIDC_FUNCTIONAL_USERNAME;
  const adminPassword = process.env.PLAYWRIGHT_OIDC_FUNCTIONAL_PASSWORD;
  test.skip(!admin || !adminPassword, "Compte administrateur fonctionnel de recette requis");
  await page.goto("/registre");
  await page.getByRole("link", { name: "Se connecter" }).click();
  await completeKeycloakLogin(page, admin!, adminPassword!);
  await expect(page.getByRole("heading", { name: "Accès au courrier entrant refusé" })).toBeVisible();
  await page.goto("/");
  const mainNavigation = page.getByRole("complementary", { name: "Navigation principale" });
  await expect(mainNavigation.getByRole("link", { name: "Administration" })).toBeVisible();
  for (const theme of ["Courrier entrant", "Courrier sortant", "Mes courriers à traiter", "Archives", "Rechercher un courrier"]) {
    await expect(page.getByRole("link", { name: theme, exact: true })).toHaveCount(0);
  }

  for (const [path, heading] of [
    ["/archives", "Accès aux archives refusé"],
    ["/sortant", "Accès au courrier sortant refusé"],
    ["/bannettes", "Accès aux courriers à traiter refusé"],
    ["/administration/audit", "Accès refusé"],
  ]) {
    await page.goto(path);
    await expect(page.getByRole("heading", { name: heading, exact: true })).toBeVisible();
    await expect(page.getByRole("link", { name: "Se connecter" })).toHaveCount(0);
  }

  await page.goto("/administration");
  await expect(page.getByRole("link", { name: /Journal d’audit/ })).toHaveCount(0);
  await page.getByRole("link", { name: /Entités et périmètres/ }).click();
  const code = `E2E-${Date.now()}`;
  await page.getByLabel("Nom de l’unité").fill("Unité de recette");
  await page.getByLabel("Code", { exact: true }).fill(code);
  await page.getByRole("button", { name: "Créer l’unité" }).click();
  await expect(page.getByText("Unité créée.", { exact: true })).toBeVisible();
  await expect(page.getByRole("cell", { name: code, exact: true })).toBeVisible();

  await page.goto("/administration/habilitations");
  await expect(page.getByRole("columnheader", { name: "Rôle", exact: true })).toBeVisible();
  await expect(page.getByRole("link", { name: "Administrer les rôles dans Keycloak" })).toBeVisible();
  await page.goto("/administration/utilisateurs");
  await expect(page.getByRole("heading", { name: "Déconnexion", exact: true })).toBeVisible();

  for (const [path, label, section] of [
    ["/administration/utilisateurs", "Ouvrir la gestion des utilisateurs dans Keycloak", "users"],
    ["/administration/habilitations", "Administrer les rôles dans Keycloak", "roles"],
  ]) {
    await page.goto(path);
    await expect(page.getByText(/La console réutilise votre session Keycloak/)).toBeVisible();
    const link = page.getByRole("link", { name: `${label} (nouvel onglet)`, exact: true });
    const href = new URL((await link.getAttribute("href"))!);
    const applicationRealm = href.hash.split("/")[1];
    const adminRealm = process.env.SYSGEC_KEYCLOAK_ADMIN_REALM || applicationRealm;
    expect(href.pathname).toContain(`/admin/${adminRealm}/console/`);
    expect(href.hash).toMatch(new RegExp(`^#/[^/]+/${section}$`));
    const popupPromise = page.waitForEvent("popup");
    await link.click();
    const popup = await popupPromise;
    await expect.poll(() => new URL(popup.url()).origin).toBe(href.origin);
    if (adminRealm === "master") {
      await expect(popup).toHaveURL(/\/realms\/master\/protocol\/openid-connect\/auth/);
    }
    await popup.close();
    await expect(page).toHaveURL(new RegExp(`${path}$`));
    await page.getByRole("link", { name: /Retour au tableau de bord d’administration/ }).click();
    await expect(page).toHaveURL(/\/administration$/);
    await expect(page.getByRole("heading", { name: "Administration", exact: true })).toBeVisible();
  }
});

test("ouvre la gestion Keycloak des utilisateurs et rôles avec la session SYSGEC", async ({ page }) => {
  const admin = process.env.PLAYWRIGHT_OIDC_CONSOLE_ADMIN_USERNAME;
  const adminPassword = process.env.PLAYWRIGHT_OIDC_CONSOLE_ADMIN_PASSWORD;
  test.skip(!admin || !adminPassword, "Compte disposant des droits de gestion Keycloak dans le domaine SYSGEC requis");
  await page.goto("/api/auth/login?returnTo=/administration");
  await completeKeycloakLogin(page, admin!, adminPassword!);
  await expect(page.getByRole("heading", { name: "Administration", exact: true })).toBeVisible();

  for (const [path, linkName, section, createLabel] of [
    ["/administration/utilisateurs", /Ouvrir la gestion des utilisateurs dans Keycloak/, "users", /^(Add|Create) user$/i],
    ["/administration/habilitations", /Administrer les rôles dans Keycloak/, "roles", /^Create role$/i],
  ] as const) {
    await page.goto(path);
    const [popup] = await Promise.all([
      page.waitForEvent("popup"),
      page.getByRole("link", { name: linkName }).click(),
    ]);
    try {
      const create = popup.getByText(createLabel);
      await expect(create).toBeVisible({ timeout: 15_000 });
      const consoleUrl = new URL(popup.url());
      const [, loginRealm] = consoleUrl.pathname.match(/\/admin\/([^/]+)\/console\//) ?? [];
      expect(consoleUrl.hash).toBe(`#/${loginRealm}/${section}`);
      await expect(popup.locator("input#username")).toHaveCount(0);
    } finally {
      await popup.close();
    }
    await page.getByRole("link", { name: /Retour au tableau de bord d’administration/ }).click();
    await expect(page).toHaveURL(/\/administration$/);
  }
});

test("l’auditeur consulte le journal sans accès aux habilitations", async ({ page }) => {
  const auditor = process.env.PLAYWRIGHT_OIDC_AUDITOR_USERNAME;
  const auditorPassword = process.env.PLAYWRIGHT_OIDC_AUDITOR_PASSWORD;
  test.skip(!auditor || !auditorPassword, "Compte auditeur de recette requis");
  await page.goto("/administration/audit");
  await page.getByRole("link", { name: "Se connecter" }).click();
  await completeKeycloakLogin(page, auditor!, auditorPassword!);
  await expect(page.getByRole("heading", { name: "Événements enregistrés" })).toBeVisible();
  await expect(page.getByRole("columnheader", { name: "Action", exact: true })).toBeVisible();
  await page.goto("/");
  await page.getByRole("link", { name: "Administration", exact: true }).click();
  await expect(page.getByRole("link", { name: /Journal d’audit/ })).toBeVisible();
  await expect(page.getByRole("link", { name: /Entités et périmètres/ })).toHaveCount(0);
  await expect(page.getByRole("link", { name: /Rôles et accès/ })).toHaveCount(0);
  await page.goto("/administration/habilitations");
  await expect(page.getByRole("heading", { name: "Accès refusé", exact: true })).toBeVisible();
});

test("un agent de traitement voit ses rubriques métier et ses notifications", async ({ page }) => {
  test.skip(!scopedUsername || !scopedPassword, "Compte agent de traitement de recette requis");
  await page.goto("/connexion");
  await page.getByRole("link", { name: "Se connecter" }).click();
  await completeKeycloakLogin(page, scopedUsername!, scopedPassword!);
  const navigation = page.getByRole("complementary", { name: "Navigation principale" });
  for (const theme of ["Courrier entrant", "Courrier sortant", "Mes courriers à traiter"]) {
    await expect(navigation.getByRole("link", { name: theme, exact: true })).toBeVisible();
  }
  await expect(navigation.getByRole("link", { name: /Notifications/ })).toBeVisible();
  await expect(navigation.getByRole("link", { name: "Administration" })).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Archives", exact: true })).toHaveCount(0);
  await page.goto("/administration");
  await expect(page.getByRole("heading", { name: "Accès refusé" })).toBeVisible();
});

test("le signataire accède à sa file et le bureau du courrier en est exclu", async ({ page, browser, baseURL }) => {
  const signatory = process.env.PLAYWRIGHT_OIDC_SIGNATORY_USERNAME;
  const signatoryPassword = process.env.PLAYWRIGHT_OIDC_SIGNATORY_PASSWORD;
  const pendingReference = process.env.PLAYWRIGHT_SIGNATURE_PENDING_REFERENCE;
  const otherReference = process.env.PLAYWRIGHT_OUTGOING_HISTORY_OUTSIDE_SCOPE_REFERENCE;
  test.skip(!signatory || !signatoryPassword || !pendingReference || !otherReference || !username || !password,
    "Comptes de recette et courriers dans deux états requis");
  await page.goto("/connexion");
  await page.getByRole("link", { name: "Se connecter" }).click();
  await completeKeycloakLogin(page, signatory!, signatoryPassword!);
  const label = "Mes courriers à traiter";
  await page.getByRole("link", { name: label, exact: true }).click();
  await expect(page.getByRole("heading", { name: label })).toBeVisible();
  const pending = page.getByRole("row").filter({ hasText: pendingReference! });
  await expect(pending.getByRole("cell", { name: "Signer", exact: true })).toBeVisible();
  await expect(page.getByText(otherReference!, { exact: true })).toHaveCount(0);
  await pending.getByRole("link", { name: pendingReference, exact: true }).click();
  await expect(page).toHaveURL(/\/sortant\?file=signature&courrier=/);
  await expect(pending.getByRole("button", { name: "Déposer la version signée" })).toBeVisible();
  await expect(pending.getByRole("button", { name: "Approuver le projet" })).toHaveCount(0);

  const clerk = await browser.newContext({ baseURL });
  try {
    const clerkPage = await clerk.newPage();
    await clerkPage.goto("/connexion");
    await clerkPage.getByRole("link", { name: "Se connecter" }).click();
    await completeKeycloakLogin(clerkPage, username!, password!);
    await expect(clerkPage.getByRole("navigation").getByRole("link", { name: "Courrier sortant", exact: true })).toBeVisible();
    await clerkPage.getByRole("link", { name: label, exact: true }).click();
    await expect(clerkPage.getByRole("heading", { name: label })).toBeVisible();
    await expect(clerkPage.getByText(pendingReference!, { exact: true })).toHaveCount(0);
    const scanReference = process.env.PLAYWRIGHT_TASKS_SCAN_REFERENCE;
    if (scanReference) {
      const scan = clerkPage.getByRole("link", { name: scanReference, exact: true });
      const scanRow = clerkPage.getByRole("row").filter({ has: scan });
      await expect(scanRow.getByRole("cell", { name: "Déposer le scan", exact: true })).toBeVisible();
      await scan.click();
      await expect(clerkPage.getByRole("button", { name: "Déposer et archiver le scan" })).toBeVisible();
    }
    await clerkPage.goto("/sortant?file=signature");
    await expect(clerkPage.getByRole("heading", { name: "Accès à la file de signature refusé" })).toBeVisible();
    await expect(clerkPage.getByText(pendingReference!, { exact: true })).toHaveCount(0);
  } finally {
    await clerk.close();
  }
});

test("crée une réponse liée depuis un entrant et refuse le formulaire au bureau du courrier", async ({ page, browser, baseURL }) => {
  test.skip(!scopedUsername || !scopedPassword || !username || !password || !firstTaskReference,
    "Compte agent, compte bureau du courrier et dossier affecté requis");
  await page.goto("/api/auth/login?returnTo=/registre");
  await completeKeycloakLogin(page, scopedUsername!, scopedPassword!);
  await page.getByRole("link", { name: firstTaskReference, exact: true }).click();
  await expect(page.getByRole("heading", { name: firstTaskReference, exact: true })).toBeVisible();
  const incomingPath = new URL(page.url()).pathname;
  await expect(page.getByRole("link", { name: "Répondre", exact: true })).toHaveCount(0);
  await page.getByRole("button", { name: "Prendre en charge" }).click();
  const replyLink = page.getByRole("link", { name: "Répondre", exact: true });
  const replyPath = (await replyLink.getAttribute("href"))!;
  await replyLink.click();
  await expect(page.getByRole("heading", { name: "Répondre au courrier" })).toBeVisible();
  await expect(page.getByText(`En réponse au courrier ${firstTaskReference}`)).toBeVisible();
  await expect(page.getByLabel("Objet")).toHaveValue(/^Re : /);
  await expect(page.getByLabel("Destinataire", { exact: true })).not.toHaveValue("");
  const subject = `Projet de réponse de recette ${Date.now()}`;
  await page.getByLabel("Objet").fill(subject);
  await page.getByLabel("Date du courrier").fill("2026-12-21T10:00");
  await page.getByLabel("Projet de courrier").fill("Texte de la réponse de recette.");
  await page.getByRole("button", { name: "Créer le projet de réponse" }).click();
  await expect(page).toHaveURL(/\/sortant\?ouvrir=1&courrier=/);
  await expect(page.getByRole("status").filter({ hasText: "Projet de réponse créé et rattaché" })).toBeVisible();
  await expect(page.getByLabel("Texte du projet")).toHaveValue("Texte de la réponse de recette.");
  await page.goto("/sortant");
  await expect(page.getByRole("cell", { name: subject })).toBeVisible();
  await page.goto(incomingPath);
  await expect(page.getByText("En attente de réponse", { exact: true })).toBeVisible();
  await expect(page.getByRole("region", { name: "Chronologie du courrier" })).toContainText("Préparation de la réponse");

  const clerk = await browser.newContext({ baseURL });
  try {
    const clerkPage = await clerk.newPage();
    await clerkPage.goto(incomingPath);
    await clerkPage.getByRole("link", { name: "Se connecter" }).click();
    await completeKeycloakLogin(clerkPage, username!, password!);
    await expect(clerkPage.getByRole("heading", { name: firstTaskReference, exact: true })).toBeVisible();
    await expect(clerkPage.getByRole("link", { name: "Répondre", exact: true })).toHaveCount(0);
    await clerkPage.goto(replyPath);
    await expect(clerkPage.getByRole("heading", { name: "Création d’une réponse non autorisée" })).toBeVisible();
    await expect(clerkPage.getByRole("button", { name: "Créer le projet de réponse" })).toHaveCount(0);
  } finally {
    await clerk.close();
  }
});

test("conserve la saisie du second onglet si le brouillon a changé", async ({ page, context }) => {
  const draftId = process.env.PLAYWRIGHT_DRAFT_ID;
  test.skip(!draftId || !username || !password, "Brouillon de recette et compte auteur requis");
  const path = `/sortant?ouvrir=1&courrier=${encodeURIComponent(draftId!)}`;
  await page.goto(`/api/auth/login?returnTo=${encodeURIComponent(path)}`);
  await completeKeycloakLogin(page, username!, password!);
  const first = page.getByLabel(/Texte du projet/);
  await expect(first).toBeVisible();
  const other = await context.newPage();
  await other.goto(path);
  const second = other.getByLabel(/Texte du projet/);
  await expect(second).toHaveValue(await first.inputValue());
  const revision = `Version retenue ${Date.now()}`;
  await second.fill("Saisie à conserver");
  await expect(second).toHaveValue("Saisie à conserver");
  await expect(other.getByRole("button", { name: "Soumettre pour approbation" })).toBeDisabled();
  await first.fill(revision);
  await page.getByRole("button", { name: "Enregistrer les modifications" }).click();
  await expect(page.getByText("Action enregistrée.", { exact: true })).toBeVisible();
  await other.getByRole("button", { name: "Enregistrer les modifications" }).click();
  await expect(other.locator("form").getByRole("alert")).toContainText("Le courrier a changé");
  await expect(second).toHaveValue("Saisie à conserver");
  await expect(other.getByRole("button", { name: "Enregistrer les modifications" })).toBeDisabled();
  await page.reload();
  await expect(first).toHaveValue(revision);
});

test("historique personnel des traitements, filtres, pagination et isolement", async ({ page, context }) => {
  const ref = process.env.PLAYWRIGHT_TASKS_FIRST_REFERENCE;
  test.skip(!ref?.startsWith("ARR-SESSION-") || !scopedUsername || !scopedPassword || !username || !password,
    "Arrivée de recette avec 23 instructions et deux identités requises");
  test.setTimeout(100_000);
  await page.goto("/api/auth/login?returnTo=/bannettes");
  await completeKeycloakLogin(page, scopedUsername!, scopedPassword!);
  const history = page.getByRole("link", { name: "Mes traitements effectués" });
  await history.click();
  await expect(history).toHaveAttribute("aria-current", "page");
  await expect(page.getByRole("heading", { name: "Mes traitements effectués", level: 1 })).toBeVisible();
  const form = page.getByRole("form", { name: "Filtrer mes traitements" });
  const table = page.getByRole("table", { name: "Historique des traitements" });
  const rows = table.locator("tbody tr");
  await form.getByLabel("Du (UTC)").fill("2026-05-06");
  await form.getByLabel("Au (UTC)").fill("2026-05-06");
  await form.getByLabel("Référence").fill(ref!.toLowerCase());
  await form.getByLabel("Type de traitement").selectOption("INSTRUCTION_ADDED");
  await form.getByLabel("Destination").fill("daf");
  await form.getByRole("button", { name: "Filtrer" }).click();
  await expect(page).toHaveURL(/destination=daf/);
  await expect(rows).toHaveCount(20);
  await expect(rows.first()).toContainText("Ajout d’une instruction");
  await expect(rows.first()).toContainText("Direction administrative (DAF)");
  await expect(rows.first()).toContainText("En cours de traitement");
  await page.getByRole("link", { name: "Page suivante" }).click();
  await expect(rows).toHaveCount(3);
  await expect(form.getByLabel("Destination")).toHaveValue("daf");
  await expect(form.getByLabel("Type de traitement")).toHaveValue("INSTRUCTION_ADDED");
  await page.getByRole("link", { name: "Page précédente" }).click();
  await expect(rows).toHaveCount(20);
  await form.getByLabel("Destination").fill("Introuvable");
  await form.getByRole("button", { name: "Filtrer" }).click();
  await expect(page.getByRole("heading", { name: "Aucun traitement trouvé" })).toBeVisible();
  await form.getByLabel("Du (UTC)").fill("2026-05-07");
  await form.getByRole("button", { name: "Filtrer" }).click();
  await expect(page.getByRole("heading", { name: "Filtres invalides" })).toBeVisible();
  await form.getByRole("link", { name: "Réinitialiser" }).click();
  await expect(form.getByLabel("Référence")).toHaveValue("");
  await page.setViewportSize({ width: 375, height: 812 });
  await expect(table).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await rows.filter({ hasText: ref! }).first().getByRole("link").click();
  await expect(page.getByRole("heading", { name: ref, exact: true })).toBeVisible();

  // Le bureau peut consulter cette arrivée mais ne doit pas hériter des actes de l’agent.
  await context.clearCookies();
  await page.goto("/api/auth/login?returnTo=/bannettes");
  await completeKeycloakLogin(page, username!, password!);
  await history.click();
  await form.getByLabel("Référence").fill(ref!);
  await form.getByRole("button", { name: "Filtrer" }).click();
  await expect(page.getByRole("heading", { name: "Aucun traitement trouvé" })).toBeVisible();
  await page.getByRole("link", { name: "À traiter", exact: true }).click();
  await expect(page).toHaveURL(/\/bannettes$/);
  await expect(page.getByRole("heading", { name: "Mes courriers à traiter", level: 1 })).toBeVisible();
});
