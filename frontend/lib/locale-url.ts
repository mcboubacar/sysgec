export type UiLocale = "fr" | "ar";

export function withUiLocale(target: string, locale: UiLocale): string {
  const url = new URL(target, "http://sysgec.local");
  if (url.origin !== "http://sysgec.local") throw new Error("Chemin local attendu");
  if (locale === "ar") url.searchParams.set("lang", "ar");
  return url.pathname + url.search + url.hash;
}
