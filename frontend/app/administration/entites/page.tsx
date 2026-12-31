import { redirect } from "next/navigation";
import Link from "next/link";
import { PortalPage } from "../../../components/portal-page";
import { createOrganizationUnit, getCurrentUser, getUnits } from "../../../lib/api";
import { getAccessToken } from "../../../lib/session";
import { AdministrationAccess } from "../access";
import { unitsTranslations } from "../../../lib/admin-translations";
import { withUiLocale } from "../../../lib/locale-url";

const path = "/administration/entites";

async function createUnit(data: FormData) {
  "use server";
  const locale = data.get("lang") === "ar" ? "ar" : "fr";
  const returnPath = withUiLocale(path, locale);
  const token = await getAccessToken();
  if (!token) redirect(`/api/auth/login?returnTo=${encodeURIComponent(returnPath)}`);
  const name = String(data.get("name") ?? "").trim();
  const code = String(data.get("code") ?? "").trim().toUpperCase();
  const parent_id = String(data.get("parent_id") ?? "") || null;
  const response = await createOrganizationUnit(token, { name, code, parent_id }).catch(() => null);
  if (response?.status === 401) redirect(`/api/auth/login?returnTo=${encodeURIComponent(returnPath)}`);
  redirect(withUiLocale(`${path}?creation=${response?.ok ? "ok" : response?.status === 403 ? "refus" : "echec"}`, locale));
}

export default async function EntitiesPage({ searchParams }: { searchParams: Promise<{ creation?: string; lang?: string }> }) {
  const { creation, lang } = await searchParams;
  const locale = lang === "ar" ? "ar" : "fr";
  const t = unitsTranslations[locale];
  const token = await getAccessToken();
  const me = await getCurrentUser(token);
  const allowed = me.data?.access.organization;
  const units = allowed ? await getUnits(token) : undefined;
  const activeUnits = units?.data ?? [];
  const unitNames = new Map(activeUnits.map((unit) => [unit.id, unit.name]));

  return <PortalPage eyebrow={t.eyebrow} title={t.title} intro={t.intro} backLabel={locale === "ar" ? "لوحة القيادة" : "Tableau de bord"} language={locale}>
    <div lang={locale} dir={locale === "ar" ? "rtl" : "ltr"}>
    <Link className="back-link" href={withUiLocale("/administration", locale)}>{locale === "ar" ? "→" : "←"} {t.back}</Link>
    {me.state === "error" ? <p role="alert">{me.message}</p> : !allowed ? (
      <AdministrationAccess status={me.state === "ready" ? 403 : me.status} path={path} locale={locale} />
    ) : units?.state !== "ready" ? <p role="alert">{t.unavailable}</p> : <>
      {creation === "ok" && <p role="status">{t.created}</p>}
      {creation === "refus" && <p role="alert">{t.denied}</p>}
      {creation === "echec" && <p role="alert">{t.failed}</p>}
      <section className="panel" aria-labelledby="create-unit">
        <h2 id="create-unit">{t.create}</h2>
        <form className="entry-form" action={createUnit}>
          {locale === "ar" && <input type="hidden" name="lang" value="ar" />}
          <label>{t.name}<input name="name" maxLength={200} required /></label>
          <label>{t.code}<input name="code" pattern="[A-Za-z0-9_\-]{2,50}" minLength={2} maxLength={50} required /></label>
          <label>{t.parent}<select name="parent_id" defaultValue="">
            <option value="">{t.noParent}</option>
            {activeUnits.filter(unit => unit.level < 5).map(unit => <option key={unit.id} value={unit.id}>{unit.name} ({unit.code})</option>)}
          </select></label>
          <button className="primary-button dark" type="submit">{t.submit}</button>
        </form>
      </section>
      <section className="panel notice-panel">
        <h2>{t.list}</h2>
        {activeUnits.length === 0 ? <p>{t.empty}</p> : (
          <div className="table-scroll"><table>
            <thead><tr><th>{t.code}</th><th>{t.shortName}</th><th>{t.attachment}</th><th>{t.level}</th></tr></thead>
            <tbody>{activeUnits.map(unit => <tr key={unit.id}><td>{unit.code}</td><td dir="auto">{unit.name}</td><td dir="auto">{unit.parent_id ? unitNames.get(unit.parent_id) ?? "—" : t.root}</td><td>{unit.level}</td></tr>)}</tbody>
          </table></div>
        )}
      </section>
    </>}
    </div>
  </PortalPage>;
}
