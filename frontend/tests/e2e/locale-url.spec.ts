import { expect, test } from "@playwright/test";
import { withUiLocale } from "../../lib/locale-url";

test("les retours de commande conservent la langue et les paramètres", () => {
  expect(withUiLocale("/registre/123?error=403", "ar")).toBe("/registre/123?error=403&lang=ar");
  expect(withUiLocale("/sortant?file=signature&page=2&error=piece", "ar"))
    .toBe("/sortant?file=signature&page=2&error=piece&lang=ar");
  expect(withUiLocale("/sortant?ouvrir=1&courrier=123&ok=cloture", "ar"))
    .toBe("/sortant?ouvrir=1&courrier=123&ok=cloture&lang=ar");
  expect(withUiLocale("/registre/123?ok=1", "fr")).toBe("/registre/123?ok=1");
  expect(() => withUiLocale("https://example.org/", "ar")).toThrow("Chemin local attendu");
});
