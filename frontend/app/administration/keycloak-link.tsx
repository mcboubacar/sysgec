import { keycloakConsole } from "../../lib/oidc";
import { keycloakLinkTranslations } from "../../lib/admin-translations";
import type { UiLocale } from "../../lib/locale-url";

export function KeycloakLink({ section, label, locale = "fr" }: { section: "users" | "roles"; label: string; locale?: UiLocale }) {
  const t = keycloakLinkTranslations[locale];
  return (
    <>
      <p className="form-help">
        {t.help}
      </p>
      <a className="secondary-button" href={keycloakConsole(section)} target="_blank" rel="noopener noreferrer">
        {label} ({t.newTab})
      </a>
      <p className="form-help">{t.return}</p>
    </>
  );
}
