import Link from "next/link";
import { PortalPage } from "../../components/portal-page";
import { getCurrentUser } from "../../lib/api";
import { getAccessToken } from "../../lib/session";
import { AdministrationAccess } from "./access";
import { administrationTranslations } from "../../lib/admin-translations";
import { withUiLocale } from "../../lib/locale-url";

export default async function AdministrationPage({ searchParams }: { searchParams: Promise<{ lang?: string }> }) {
  const locale = (await searchParams).lang === "ar" ? "ar" : "fr";
  const t = administrationTranslations[locale];
  const result = await getCurrentUser(await getAccessToken());
  const access = result.data?.access;
  return <PortalPage eyebrow={t.eyebrow} title={t.title} intro={t.intro} backLabel={t.back} language={locale}>
    <div lang={locale} dir={locale === "ar" ? "rtl" : "ltr"}>
    {result.state === "error" ? <p role="alert">{result.message}</p> :
      access?.organization || access?.identities || access?.audit ? (
        <section className="admin-grid">
          {access.organization && <Link className="panel admin-card" href={withUiLocale("/administration/entites", locale)}><h2>{t.units}</h2><p>{t.unitsIntro}</p></Link>}
          {access.organization && <Link className="panel admin-card" href={withUiLocale("/contacts", locale)}><h2>{t.contacts}</h2><p>{t.contactsIntro}</p></Link>}
          {access.identities && <Link className="panel admin-card" href={withUiLocale("/administration/utilisateurs", locale)}><h2>{t.users}</h2><p>{t.usersIntro}</p></Link>}
          {access.organization && <Link className="panel admin-card" href={withUiLocale("/administration/habilitations", locale)}><h2>{t.permissions}</h2><p>{t.permissionsIntro}</p></Link>}
          {access.audit && <Link className="panel admin-card" href={withUiLocale("/administration/audit", locale)}><h2>{t.audit}</h2><p>{t.auditIntro}</p></Link>}
        </section>
      ) : <AdministrationAccess status={result.state === "ready" ? 403 : result.status} path="/administration" locale={locale} />}
    </div>
  </PortalPage>;
}
