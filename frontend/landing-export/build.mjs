import { spawnSync } from "node:child_process";
import { copyFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { join } from "node:path";

const project = import.meta.dirname;
const out = join(project, "out");
const basePath = process.env.SYSGEC_PAGES_BASE_PATH ?? "/sysgec";
const login = process.env.SYSGEC_PAGES_LOGIN_URL || "";

if (basePath && !/^\/[a-z0-9][a-z0-9._-]*$/i.test(basePath)) {
  throw new Error("SYSGEC_PAGES_BASE_PATH doit être vide ou de la forme /nom-du-depot.");
}
if (login) {
  const url = URL.parse(login);
  if (!url || url.protocol !== "https:" || url.username || url.password || url.search || url.hash) {
    throw new Error("SYSGEC_PAGES_LOGIN_URL doit être une URL HTTPS sans identifiants, paramètres ni fragment.");
  }
}

const require = createRequire(import.meta.url);
const build = spawnSync(process.execPath, [require.resolve("next/dist/bin/next"), "build", project, "--webpack"], {
  stdio: "inherit",
});
if (build.error) throw build.error;
if (build.status !== 0) process.exit(build.status ?? 1);

for (const file of [
  "courrier-sysgec.webp",
  "sysgec-60s-affiche.webp",
  "sysgec-60s-ar-affiche.webp",
  "sysgec-60s.mp4",
  "sysgec-60s-ar.mp4",
]) {
  copyFileSync(join(project, "..", "public", file), join(out, file));
}
writeFileSync(join(out, ".nojekyll"), "");
writeFileSync(join(out, "index.html"), `<!doctype html>
<html lang="fr">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="refresh" content="0;url=${basePath}/fr/">
<title>SYSGEC</title>
<a href="${basePath}/fr/" lang="fr">Français</a>
<a href="${basePath}/ar/" lang="ar" dir="rtl">العربية</a>
</html>
`);
console.log(`Export GitHub Pages disponible dans ${out}`);
