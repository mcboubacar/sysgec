import { expect, test } from "@playwright/test";

test("la présentation publique illustre les quatre contextes et renvoie à la connexion", async ({ page }) => {
  await page.goto("/connexion");
  await page.getByRole("link", { name: /Découvrir SYSGEC/ }).click();
  await expect(page).toHaveURL(/\/presentation$/);
  for (const [name, example] of [
    ["Grande entreprise", "fournisseur"],
    ["PME", "client"],
    ["Organisation internationale", "bureau régional"],
    ["Administration publique", "réunion avant vendredi"],
  ]) {
    const choice = page.getByRole("button", { name, exact: true });
    await choice.click();
    await expect(choice).toHaveAttribute("aria-pressed", "true");
    await expect(page.getByRole("heading", { name: new RegExp(example) })).toBeVisible();
  }
  await page.getByRole("link", { name: "Se connecter" }).click();
  await expect(page).toHaveURL(/\/connexion$/);
});

test("sur mobile, les deux appels à la démonstration partagent un brouillon sans destinataire", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("/presentation");
  const requests = page.getByRole("button", { name: "Demander une démonstration" });
  await requests.first().click();
  const draft = page.getByRole("textbox", { name: "Votre message" });
  const message = "Démonstration pour l’équipe A & B ? #1";
  await draft.fill(message);
  await page.keyboard.press("Escape");
  await requests.last().click();
  await expect(draft).toHaveValue(message);
  const href = await page.getByRole("link", { name: "Ouvrir ma messagerie" }).getAttribute("href");
  const url = new URL(href!);
  expect(url.protocol).toBe("mailto:");
  expect(url.pathname).toBe("");
  expect(url.searchParams.get("body")).toBe(message);
  expect(url.searchParams.get("subject")).toContain("SYSGEC");
  await page.getByRole("button", { name: "Fermer" }).click();
  await expect(requests.last()).toBeFocused();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375);
});

for (const width of [375, 1440]) {
  test(`le lecteur lit les versions française et arabe à ${width} px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 812 });
    const poster = page.waitForResponse((response) => response.url().endsWith("/sysgec-60s-affiche.webp"));
    await page.goto("/presentation");
    expect((await poster).ok()).toBe(true);
    await page.getByRole("link", { name: "Voir la vidéo (1 min)" }).click();
    await expect(page).toHaveURL(/#video$/);
    const video = page.locator("video");
    await expect(video).toBeInViewport();
    expect((await video.boundingBox())?.width).toBeLessThanOrEqual(width);

    const french = page.getByRole("link", { name: "Français" });
    const arabic = page.getByRole("link", { name: "العربية" });
    await expect(french).toHaveAttribute("aria-current", "page");

    async function verifyPlayback(path: string) {
      await expect(video).toHaveJSProperty("paused", true);
      const source = await video.evaluate(async (element: HTMLVideoElement) => {
        element.muted = true;
        await element.play();
        return new URL(element.currentSrc).pathname;
      });
      expect(source).toBe(path);
      await expect.poll(() => video.evaluate((element: HTMLVideoElement) => element.currentTime)).toBeGreaterThan(0);
      await expect(video).toHaveJSProperty("duration", 60);
    }

    await verifyPlayback("/sysgec-60s.mp4");
    const arabicPoster = page.waitForResponse((response) => response.url().endsWith("/sysgec-60s-ar-affiche.webp"));
    await arabic.click();
    await expect(page).toHaveURL(/\/presentation\?lang=ar$/);
    expect((await arabicPoster).ok()).toBe(true);
    await expect(arabic).toHaveAttribute("aria-current", "page");
    await expect(page.locator("#presentation")).toHaveAttribute("dir", "rtl");
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("امنحوا كل مراسلة مسارًا واضحًا");
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    await page.getByRole("link", { name: "شاهدوا الفيديو (دقيقة واحدة)" }).click();
    await verifyPlayback("/sysgec-60s-ar.mp4");

    await french.click();
    await expect(french).toHaveAttribute("aria-current", "page");
    await expect(page.locator("#presentation")).toHaveAttribute("dir", "ltr");
    await expect(video.locator("source")).toHaveAttribute("src", "/sysgec-60s.mp4");
    await expect(video).toHaveJSProperty("currentTime", 0);
    await expect(video).toHaveJSProperty("paused", true);
  });
}

test("l’adresse arabe conserve la langue du brouillon et de la connexion", async ({ page }) => {
  await page.goto("/presentation?lang=ar");
  await page.getByRole("button", { name: "منظمة دولية" }).click();
  await expect(page.getByRole("heading", { name: /المكتب الإقليمي/ })).toBeVisible();
  await page.getByRole("button", { name: "اطلبوا عرضًا توضيحيًا" }).first().click();
  const draft = page.getByRole("textbox", { name: "رسالتكم" });
  await expect(draft).toHaveValue(/اسم المؤسسة/);
  await expect(page.getByRole("link", { name: "فتح تطبيق البريد" })).toBeVisible();
  await page.getByRole("button", { name: "إغلاق" }).click();
  await page.getByRole("link", { name: "تسجيل الدخول" }).click();
  await expect(page).toHaveURL(/\/connexion\?lang=ar$/);
  await page.getByRole("link", { name: "تعرّف على SYSGEC" }).click();
  await expect(page).toHaveURL(/\/presentation\?lang=ar$/);
});
