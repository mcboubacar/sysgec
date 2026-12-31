import { redirect } from "next/navigation";
import { RegistryPagination } from "../../components/registry-controls";
import { getArchive, getCurrentUser, getUnits } from "../../lib/api";
import { filterValue, registryPage } from "../../lib/registry";
import { getAccessToken } from "../../lib/session";
import { AccessState, PortalPage } from "../../components/portal-page";
import { archiveRetentionContent, archiveTranslations } from "../../lib/archive-translations";
import { withUiLocale } from "../../lib/locale-url";

async function addFinalScan(id: string, data: FormData) {
  "use server";

  const locale = data.get("lang") === "ar" ? "ar" : "fr";
  const anchor = "#archive-" + id;
  const token = await getAccessToken();
  if (!token) redirect("/api/auth/login?returnTo=" + encodeURIComponent(withUiLocale("/archives", locale)));

  const file = data.get("scan");
  if (!(file instanceof File) || !file.size) redirect(withUiLocale("/archives?scan=invalid" + anchor, locale));
  const upload = new FormData();
  upload.set("file", file);
  const api = process.env.SYSGEC_INTERNAL_API_URL ?? "http://backend:8000";
  const response = await fetch(api + "/api/v1/archive/" + encodeURIComponent(id) + "/document", {
    method: "POST",
    headers: { Authorization: "Bearer " + token },
    body: upload,
  });

  if (response.status === 401) redirect("/api/auth/login?returnTo=" + encodeURIComponent(withUiLocale("/archives", locale)));
  const result = response.ok ? "added" : response.status === 423 ? "quarantine" : "failed";
  redirect(withUiLocale("/archives?scan=" + result + anchor, locale));
}

export default async function ArchivesPage({ searchParams }: {
  searchParams: Promise<{ scan?: string; q?: string; mode?: string; reference?: string; keyword?: string; type?: string; unite?: string; page?: string; lang?: string }>;
}) {
  const params = await searchParams;
  const locale = params.lang === "ar" ? "ar" : "fr";
  const t = archiveTranslations[locale];
  const token = await getAccessToken();
  const user = await getCurrentUser(token);
  const units = user.state === "ready" && user.data.access.archives ? await getUnits(token) : null;
  const global = user.state === "ready" && user.data.roles.some((role) => ["MAIL_OFFICE", "ROUTING_AUTHORITY"].includes(role));
  const visibleUnits = units?.state === "ready" ? units.data.filter((unit) => global || (user.state === "ready" && user.data.unit_ids.includes(unit.id))) : [];
  const filters = {
    q: typeof params.q === "string" ? params.q.trim() : "",
    mode: filterValue(params.mode, ["all", "metadata", "documents"]) || "all",
    reference: typeof params.reference === "string" ? params.reference.trim() : "",
    keyword: typeof params.keyword === "string" ? params.keyword.trim() : "",
    correspondence_type: filterValue(params.type, ["INCOMING", "OUTGOING"]),
    unit_id: typeof params.unite === "string" && visibleUnits.some((unit) => unit.id === params.unite) ? params.unite : "",
  };
  const invalid = Boolean((filters.q && (filters.q.length < 2 || filters.q.length > 200)) ||
    filters.reference.length > 200 || filters.keyword.length > 100 || (filters.mode === "documents" && !filters.q) || (params.unite && !filters.unit_id));
  const page = registryPage(params.page);
  const result = user.state === "ready" && !invalid ? await getArchive(token, (page - 1) * 20, 21,
    Object.fromEntries(Object.entries(filters).filter(([, value]) => value))) : null;
  const records = result?.state === "ready" ? result.data.slice(0, 20) : [];
  const hasNext = result?.state === "ready" && result.data.length > 20;
  const { scan } = params;

  return (
    <PortalPage eyebrow={t.eyebrow} title={t.title} intro={t.intro} language={locale} backLabel={t.back}>
      <div lang={locale} dir={locale === "ar" ? "rtl" : "ltr"}>
      {locale === "ar" && <p className="language-preview" role="status">{t.preview}</p>}
      {scan === "added" && <p role="status">{t.added}</p>}
      {scan === "invalid" && <p role="alert">{t.invalidScan}</p>}
      {scan === "quarantine" && <p role="alert">{t.quarantine}</p>}
      {scan === "failed" && <p role="alert">{t.failed}</p>}
      {user.state === "ready" && user.data.access.archives && <form className="search-form" method="get" action="/archives" role="search">
        {locale === "ar" && <input type="hidden" name="lang" value="ar" />}
        <div className="search-grid">
          <label className="search-field search-wide">{t.term}<input name="q" type="search" minLength={2} maxLength={200} defaultValue={filters.q} placeholder={t.placeholder} /></label>
          <label className="search-field">{t.mode}<select name="mode" defaultValue={filters.mode}><option value="all">{t.all}</option><option value="metadata">{t.metadata}</option><option value="documents">{t.documents}</option></select></label>
          <label className="search-field">{t.reference}<input name="reference" defaultValue={filters.reference} maxLength={200} /></label>
          <label className="search-field">{t.keyword}<input name="keyword" defaultValue={filters.keyword} maxLength={100} /></label>
          <label className="search-field">{t.type}<select name="type" defaultValue={filters.correspondence_type}><option value="">{t.allTypes}</option><option value="INCOMING">{t.incoming}</option><option value="OUTGOING">{t.outgoing}</option></select></label>
          <label className="search-field">{t.unit}<select name="unite" defaultValue={filters.unit_id}><option value="">{global ? t.allUnits : t.myUnits}</option>{visibleUnits.map((unit) => <option key={unit.id} value={unit.id}>{unit.name}</option>)}</select></label>
        </div>
        <div className="search-actions"><button className="primary-button dark" type="submit">{t.search}</button><a className="secondary-button" href={withUiLocale("/archives", locale)}>{t.clear}</a></div>
      </form>}
      {user.state !== "ready" || (user.state === "ready" && !user.data.access.archives) || result?.state === "unauthenticated" ? (
        (user.state === "ready" && !user.data.access.archives) || (result?.state === "unauthenticated" && result.status === 403)
          ? <section className="empty-state"><h2>{t.denied}</h2><p>{t.deniedMessage}</p></section>
          : <AccessState title={t.login} message={t.loginMessage} loginLabel={t.loginButton} returnTo={withUiLocale("/archives", locale)} />
      ) : invalid ? <section className="empty-state"><h2>{t.invalid}</h2><p>{t.invalidMessage}</p></section>
      : result?.state === "error" ? (
        <section className="empty-state"><h2>{t.unavailable}</h2><p>{result.message}</p></section>
      ) : records.length === 0 ? (
        <section className="empty-state"><h2>{t.empty}</h2><p>{t.emptyMessage}</p></section>
      ) : (
        <section className="registry-table">
          <div className="table-toolbar"><h2>{t.results} {page}</h2></div>
          <div className="table-scroll">
            <table>
              <thead><tr><th>{t.correspondence}</th><th>{t.linked}</th><th>{t.archivedAt}</th><th>{t.retention}</th><th>{t.location}</th></tr></thead>
              <tbody>
                {records.map(item => {
                  const retention = archiveRetentionContent(item.retention_rule, locale);
                  return (
                  <tr key={item.correspondence_id} id={`archive-${item.correspondence_id}`}>
                    <td>
                      <strong>{item.reference}</strong>
                      <small>{item.subject}</small>
                      <details>
                        <summary>{t.open}</summary>
                        <p>{t.status} {item.status === "CLOSED_WITH_REPLY" ? t.closedReply : item.status === "CLOSED_WITHOUT_REPLY" ? t.closedNoReply : t.closed}</p>
                        {item.summary && <p>{item.summary}</p>}
                        {item.final_document_id
                          ? <a href={`/api/archives/${item.correspondence_id}/document`}>{t.download}</a>
                          : <p>{t.noDocument}</p>}
                        {item.can_add_final_scan && (
                          <form className="entry-form" action={addFinalScan.bind(null, item.correspondence_id)}>
                            {locale === "ar" && <input type="hidden" name="lang" value="ar" />}
                            <label>{t.finalScan}<input type="file" name="scan" accept="application/pdf" required /></label>
                            <button className="primary-button dark">{t.addScan}</button>
                          </form>
                        )}
                      </details>
                    </td>
                    <td>{item.links.length ? (
                      <ul>
                        {item.links.map(link => (
                          <li key={link.correspondence_id}>
                            <a href={withUiLocale(`/archives?reference=${encodeURIComponent(link.reference)}#archive-${link.correspondence_id}`, locale)}>{link.label} {link.reference}</a>
                          </li>
                        ))}
                      </ul>
                    ) : "—"}</td>
                    <td>{new Date(item.archived_at).toLocaleDateString(locale === "ar" ? "ar" : "fr-FR")}</td>
                    <td lang={retention.language} dir="auto">{retention.text}</td>
                    <td>{item.physical_location ?? t.digital}</td>
                  </tr>
                ); })}
              </tbody>
            </table>
          </div>
        </section>
      )}
      {result?.state === "ready" && <RegistryPagination path="/archives" filters={{ q: filters.q, mode: filters.mode,
        ...(locale === "ar" ? { lang: "ar" } : {}),
        reference: filters.reference, keyword: filters.keyword, type: filters.correspondence_type, unite: filters.unit_id }} page={page}
        hasNext={hasNext} empty={records.length === 0} label={t.pages} labels={{ previous: t.previous, page: t.page, next: t.next, first: t.first }} />}
      </div>
    </PortalPage>
  );
}
