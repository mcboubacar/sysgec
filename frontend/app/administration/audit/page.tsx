import Link from "next/link";
import { PortalPage } from "../../../components/portal-page";
import { getAuditEntries } from "../../../lib/api";
import { getAccessToken } from "../../../lib/session";
import { AdministrationAccess, AdministrationPagination, administrationPage } from "../access";
import { arabicAuditActions, arabicAuditResources, auditTranslations } from "../../../lib/admin-translations";
import { withUiLocale } from "../../../lib/locale-url";

const path = "/administration/audit";

export default async function AuditPage({ searchParams }: { searchParams: Promise<{ page?: string; lang?: string }> }) {
  const params = await searchParams;
  const locale = params.lang === "ar" ? "ar" : "fr";
  const t = auditTranslations[locale];
  const page = administrationPage(params.page);
  const result = await getAuditEntries(await getAccessToken(), (page - 1) * 20);

  return <PortalPage eyebrow={t.eyebrow} title={t.title} intro={t.intro} backLabel={locale === "ar" ? "لوحة القيادة" : "Tableau de bord"} language={locale}>
    <div lang={locale} dir={locale === "ar" ? "rtl" : "ltr"}>
    <Link className="back-link" href={withUiLocale("/administration", locale)}>{locale === "ar" ? "→" : "←"} {t.back}</Link>
    {result.state === "unauthenticated" ? <AdministrationAccess status={result.status} path={path} locale={locale} /> :
      result.state === "error" ? <p role="alert">{result.message}</p> : <>
        <section className="panel">
          <h2>{t.heading}</h2>
          {!result.data?.length ? <p>{t.empty}</p> : (
            <div className="table-scroll"><table>
              <thead><tr><th>{t.date}</th><th>{t.action}</th><th>{t.resource}</th><th>{t.author}</th></tr></thead>
              <tbody>{result.data.slice(0, 20).map(entry => <tr key={entry.id}>
                <td><time dateTime={entry.created_at}>{new Date(entry.created_at).toLocaleString(locale === "ar" ? "ar" : "fr-FR")}</time></td>
                <td title={entry.action}>{locale === "ar" ? arabicAuditActions[entry.action] ?? entry.action : entry.action}</td><td title={entry.resource_type}>{locale === "ar" ? arabicAuditResources[entry.resource_type] ?? entry.resource_type : entry.resource_type}</td><td dir="ltr">{entry.actor_user_id ?? "—"}</td>
              </tr>)}</tbody>
            </table></div>
          )}
        </section>
        <AdministrationPagination path={path} page={page} hasNext={(result.data?.length ?? 0) > 20} locale={locale} />
      </>}
    </div>
  </PortalPage>;
}
