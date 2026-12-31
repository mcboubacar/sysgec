import Link from "next/link";
import { AccessState, PortalPage } from "../../components/portal-page";
import { getCurrentUser, getDashboard, getUnits } from "../../lib/api";
import { getAccessToken } from "../../lib/session";
import { reportTranslations } from "../../lib/directory-report-translations";
import { withUiLocale } from "../../lib/locale-url";

const globalRoles = ["MAIL_OFFICE", "ROUTING_AUTHORITY", "FUNCTIONAL_ADMIN", "AUDITOR"];
const localRoles = ["UNIT_MANAGER", "CASE_OFFICER"];
const validDate = (value: unknown): value is string =>
  typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value) && !Number.isNaN(Date.parse(value));
const formatDays = (value: number | null, locale: "fr" | "ar") => value === null ? "—" : `${value.toLocaleString(locale === "ar" ? "ar" : "fr-FR", { minimumFractionDigits: 1, maximumFractionDigits: 1 })} ${reportTranslations[locale].dayUnit}`;

export default async function ReportsPage({ searchParams }: {
  searchParams: Promise<{ debut?: string; fin?: string; unite?: string; lang?: string }>;
}) {
  const params = await searchParams;
  const locale = params.lang === "ar" ? "ar" : "fr";
  const t = reportTranslations[locale];
  const reportPath = withUiLocale("/rapports", locale);
  const token = await getAccessToken();
  const user = await getCurrentUser(token);
  if (user.state !== "ready") {
    return <PortalPage eyebrow={t.eyebrow} title={t.title} intro={t.accessIntro} backLabel={t.back} language={locale}>
      <AccessState title={t.login} message={t.loginMessage} loginLabel={t.loginButton} returnTo={reportPath} />
    </PortalPage>;
  }
  const global = user.data.roles.some((role) => globalRoles.includes(role));
  const allowed = global || (user.data.unit_ids.length > 0 && user.data.roles.some((role) => localRoles.includes(role)));
  if (!allowed) {
    return <PortalPage eyebrow={t.eyebrow} title={t.title} intro={t.accessIntro} backLabel={t.back} language={locale}>
      <section className="empty-state"><h2>{t.denied}</h2><p>{t.deniedMessage}</p></section>
    </PortalPage>;
  }
  const start = params.debut ?? "";
  const end = params.fin ?? "";
  const invalid = Boolean((start && !validDate(start)) || (end && !validDate(end)) || (start && end && start > end));
  const units = await getUnits(token);
  const visibleUnits = units.state === "ready" ? units.data.filter((unit) => global || user.data.unit_ids.includes(unit.id)) : [];
  const unitId = typeof params.unite === "string" && visibleUnits.some((unit) => unit.id === params.unite) ? params.unite : "";
  const invalidUnit = Boolean(params.unite && !unitId);
  const filters: Record<string, string> = {};
  if (start && !invalid) filters.period_start = `${start}T00:00:00Z`;
  if (end && !invalid) filters.period_end = `${end}T23:59:59.999Z`;
  if (unitId) filters.unit_id = unitId;
  const result = !invalid && !invalidUnit ? await getDashboard(token, filters) : null;
  const summary = result?.state === "ready" ? result.data : null;
  const query = new URLSearchParams({ ...(start ? { debut: start } : {}), ...(end ? { fin: end } : {}), ...(unitId ? { unite: unitId } : {}) });
  const exportLink = (format: "csv" | "xlsx") => `/api/rapports/export?${new URLSearchParams({ ...Object.fromEntries(query), format })}`;
  return <PortalPage eyebrow={t.eyebrow} title={t.title} intro={t.intro} backLabel={t.back} language={locale}>
    <div lang={locale} dir={locale === "ar" ? "rtl" : "ltr"}>
    <form className="registry-filters" method="get" action="/rapports" aria-label={t.filter}>
      {locale === "ar" && <input type="hidden" name="lang" value="ar" />}
      <div className="registry-filter-field"><label htmlFor="rapport-debut">{t.from}</label><input id="rapport-debut" type="date" name="debut" defaultValue={start} /></div>
      <div className="registry-filter-field"><label htmlFor="rapport-fin">{t.to}</label><input id="rapport-fin" type="date" name="fin" defaultValue={end} /></div>
      <div className="registry-filter-field"><label htmlFor="rapport-unite">{t.unit}</label><select id="rapport-unite" name="unite" defaultValue={unitId}>
        <option value="">{global ? t.allUnits : t.myUnits}</option>
        {visibleUnits.map((unit) => <option key={unit.id} value={unit.id}>{unit.name}</option>)}
      </select></div>
      <button className="primary-button dark" type="submit">{t.apply}</button>
      <Link className="secondary-button" href={reportPath}>{t.clear}</Link>
    </form>
    {invalid || invalidUnit ? <section className="empty-state"><h2>{t.invalid}</h2><p>{t.invalidMessage}</p></section>
      : result?.state === "unauthenticated" ? <section className="empty-state"><h2>{t.denied}</h2><p>{t.scopeDenied}</p></section>
      : result?.state === "error" ? <p role="alert">{result.message}</p>
      : summary && <>
        <section className="reports-grid" aria-label={t.period}>
          {[[t.received, summary.received], [t.sent, summary.sent], [t.toRoute, summary.to_route],
            [t.processing, summary.in_progress], [t.toApprove, summary.to_approve],
            [t.toSign, summary.to_sign], [t.toDispatch, summary.to_dispatch], [t.overdue, summary.overdue],
            [t.closedReply, summary.closed_with_reply], [t.closedNoReply, summary.closed_without_reply]
          ].map(([label, value]) => <article className="report-card" key={label}><span>{label}</span><strong>{value}</strong></article>)}
        </section>
        <section className="reports-grid" aria-label={t.delays}>
          <article className="report-card"><span>{t.averageProcessing}</span><strong>{formatDays(summary.average_processing_days, locale)}</strong></article>
          <article className="report-card"><span>{t.averageDispatch}</span><strong>{formatDays(summary.average_dispatch_days, locale)}</strong></article>
          <article className="report-card"><span>{t.onTime}</span><strong>{summary.on_time_rate === null ? "—" : `${summary.on_time_rate.toLocaleString(locale === "ar" ? "ar" : "fr-FR", { minimumFractionDigits: 1, maximumFractionDigits: 1 })} %`}</strong></article>
        </section>
        <div className="report-actions"><a className="secondary-button" href={exportLink("csv")}>{t.exportCsv}</a>
          <a className="secondary-button" href={exportLink("xlsx")}>{t.exportXlsx}</a></div>
        {locale === "ar" && <p className="language-preview" role="note">{t.exportNote}</p>}
        {summary.by_unit.length > 0 && <section className="registry-table" aria-label={t.byUnit}>
          <div className="table-toolbar"><h2>{t.byUnitTitle}</h2></div><div className="table-scroll"><table><thead><tr><th>{t.unit}</th><th>{t.received}</th><th>{t.sent}</th><th>{t.open}</th><th>{t.overdue}</th></tr></thead>
            <tbody>{summary.by_unit.map((unit) => <tr key={unit.unit_id ?? "none"}><th dir="auto">{unit.unit_name}</th><td>{unit.received}</td><td>{unit.sent}</td><td>{unit.open}</td><td>{unit.overdue}</td></tr>)}</tbody>
          </table></div>
        </section>}
      </>}
    </div>
  </PortalPage>;
}
