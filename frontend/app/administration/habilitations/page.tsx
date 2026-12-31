import Link from "next/link";
import { PortalPage } from "../../../components/portal-page";
import { getRoleScopes } from "../../../lib/api";
import { roleLabel } from "../../../lib/roles";
import { getAccessToken } from "../../../lib/session";
import { AdministrationAccess, AdministrationPagination, administrationPage } from "../access";
import { KeycloakLink } from "../keycloak-link";
import { permissionsTranslations } from "../../../lib/admin-translations";
import { withUiLocale } from "../../../lib/locale-url";

const path = "/administration/habilitations";

export default async function PermissionsPage({ searchParams }: { searchParams: Promise<{ page?: string; lang?: string }> }) {
  const params = await searchParams;
  const locale = params.lang === "ar" ? "ar" : "fr";
  const t = permissionsTranslations[locale];
  const page = administrationPage(params.page);
  const result = await getRoleScopes(await getAccessToken(), (page - 1) * 20);

  return <PortalPage eyebrow={t.eyebrow} title={t.title} intro={t.intro} backLabel={locale === "ar" ? "لوحة القيادة" : "Tableau de bord"} language={locale}>
    <div lang={locale} dir={locale === "ar" ? "rtl" : "ltr"}>
    <Link className="back-link" href={withUiLocale("/administration", locale)}>{locale === "ar" ? "→" : "←"} {t.back}</Link>
    {result.state === "unauthenticated" ? <AdministrationAccess status={result.status} path={path} locale={locale} /> :
      result.state === "error" ? <p role="alert">{result.message}</p> : <>
        <section className="panel admin-detail">
          <h2>{t.heading}</h2>
          <KeycloakLink section="roles" label={t.openRoles} locale={locale} />
          {!result.data?.length ? <p>{t.empty}</p> : (
            <div className="table-scroll"><table>
              <thead><tr><th>{t.user}</th><th>{t.role}</th><th>{t.unit}</th></tr></thead>
              <tbody>{result.data.slice(0, 20).map(scope => <tr key={scope.id}><td dir="auto">{scope.display_name}</td><td title={scope.role}>{roleLabel(scope.role, locale)}</td><td dir="auto">{scope.unit_name ?? t.global}</td></tr>)}</tbody>
            </table></div>
          )}
        </section>
        <AdministrationPagination path={path} page={page} hasNext={(result.data?.length ?? 0) > 20} locale={locale} />
      </>}
    </div>
  </PortalPage>;
}
