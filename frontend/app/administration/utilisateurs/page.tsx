import Link from "next/link";
import { PortalPage } from "../../../components/portal-page";
import { getCurrentUser } from "../../../lib/api";
import { mailOfficeLabel, roleLabel } from "../../../lib/roles";
import { getAccessToken } from "../../../lib/session";
import { AdministrationAccess } from "../access";
import { KeycloakLink } from "../keycloak-link";
import { usersTranslations } from "../../../lib/admin-translations";
import { withUiLocale } from "../../../lib/locale-url";

const testAccounts = [
  { username: "test-admin", role: "FUNCTIONAL_ADMIN", label: "Administrateur fonctionnel" },
  { username: "test-mail-office", role: "MAIL_OFFICE", label: mailOfficeLabel },
  { username: "test-routing", role: "ROUTING_AUTHORITY", label: "Ventilation" },
  { username: "test-manager", role: "UNIT_MANAGER", label: "Responsable d’unité" },
  { username: "test-officer", role: "CASE_OFFICER", label: "Traitement" },
  { username: "test-approver", role: "APPROVER", label: "Approbation" },
  { username: "test-signatory", role: "SIGNATORY", label: "Signature" },
  { username: "test-archive", role: "ARCHIVE_READER", label: "Lecteur des archives" },
  { username: "test-system", role: "SYSTEM_ADMIN", label: "Administrateur technique" },
  { username: "test-auditor", role: "AUDITOR", label: "Audit" },
];

export default async function UsersPage({ searchParams }: { searchParams: Promise<{ lang?: string }> }) {
  const locale = (await searchParams).lang === "ar" ? "ar" : "fr";
  const t = usersTranslations[locale];
  const result = await getCurrentUser(await getAccessToken());
  if (result.state !== "ready" || !result.data.access.identities) return <PortalPage eyebrow={t.eyebrow} title={t.title} intro={t.accessIntro} backLabel={locale === "ar" ? "لوحة القيادة" : "Tableau de bord"} language={locale}>
    {result.state === "error" ? <p role="alert">{result.message}</p> : <AdministrationAccess status={result.state === "ready" ? 403 : result.status} path="/administration/utilisateurs" locale={locale} />}
  </PortalPage>;
  return <PortalPage eyebrow={t.eyebrow} title={t.title} intro={t.intro} backLabel={locale === "ar" ? "لوحة القيادة" : "Tableau de bord"} language={locale}>
    <div lang={locale} dir={locale === "ar" ? "rtl" : "ltr"}>
    <Link className="back-link" href={withUiLocale("/administration", locale)}>{locale === "ar" ? "→" : "←"} {t.back}</Link>
    <section className="detail-grid">
      <article className="panel admin-detail">
        <p className="eyebrow">{t.identity}</p>
        <h2>{t.edit}</h2>
        <p>{t.help}</p>
        <KeycloakLink section="users" label={t.openUsers} locale={locale} />
      </article>
      <article className="panel admin-detail">
        <h2>{t.logout}</h2>
        <p>{t.logoutHelp}</p>
        <a className="secondary-button" href="/api/auth/logout">{t.logoutButton}</a>
      </article>
    </section>
    <section className="panel admin-detail">
      <p className="eyebrow">{t.demo}</p>
      <h2>{t.demoTitle}</h2>
      <div className="registry-table table-scroll"><table><thead><tr><th>{t.identifier}</th><th>{t.function}</th><th>{t.role}</th></tr></thead><tbody>{testAccounts.map((account) => <tr key={account.username}><td><strong dir="ltr">{account.username}</strong></td><td>{locale === "ar" ? roleLabel(account.role, "ar") : account.label}</td><td><span className="priority-pill normal" title={account.role}>{locale === "ar" ? roleLabel(account.role, "ar") : account.role}</span></td></tr>)}</tbody></table></div>
      <p className="form-help">{t.provisioning}</p>
    </section>
    </div>
  </PortalPage>;
}
