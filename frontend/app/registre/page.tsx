import { getCurrentUser, getIncoming } from "../../lib/api";
import { getAccessToken } from "../../lib/session";
import Link from "next/link";
import { RegistryFilters, RegistryPagination } from "../../components/registry-controls";
import { filterValue, incomingStatuses, priorityLabels, registryPage, registryPageSize, statusLabel, type RegistryQuery } from "../../lib/registry";
import { arabicStatusLabels } from "../../lib/search-translations";
import { arabicPriorityLabels, registerTranslations } from "../../lib/register-translations";

export default async function RegisterPage({ searchParams }: { searchParams: Promise<RegistryQuery> }) {
  const query = await searchParams;
  const arabic = query.lang === "ar";
  const t = registerTranslations[arabic ? "ar" : "fr"];
  const statusText = (status: string) => arabic ? arabicStatusLabels[status] ?? statusLabel(status) : statusLabel(status);
  const priorityText: Record<string, string> = arabic ? arabicPriorityLabels : priorityLabels;
  const unitView = query.vue === "entite";
  const page = registryPage(query.page);
  const filters = {
    etat: filterValue(query.etat, incomingStatuses),
    priority: filterValue(query.priority, Object.keys(priorityLabels)),
  };
  const activeFilters = Object.fromEntries(Object.entries(filters).filter(([, value]) => value));
  const viewFilter: Record<string, string> = unitView ? { vue: "entite" } : {};
  const displayFilter: Record<string, string> = { ...viewFilter, ...(arabic ? { lang: "ar" } : {}) };
  const personalHref = arabic ? "/registre?lang=ar" : "/registre";
  const unitHref = arabic ? "/registre?vue=entite&lang=ar" : "/registre?vue=entite";

  const token = await getAccessToken();
  const [result, user] = await Promise.all([getIncoming(token, (page - 1) * registryPageSize, registryPageSize + 1, { ...activeFilters, ...viewFilter }), getCurrentUser(token)]);
  const items = result.items.slice(0, registryPageSize);
  const accessMessage = result.state === "unauthenticated"
    ? { title: t.loginTitle, description: t.loginMessage }
    : result.state === "error"
      ? { title: t.unavailable, description: result.message }
      : result.state === "forbidden"
        ? { title: t.denied, description: t.deniedMessage }
        : null;

  return (
    <main className="registry-page" lang={arabic ? "ar" : "fr"} dir={arabic ? "rtl" : "ltr"}>
      <div className="registry-header">
        <div>
          <Link className="back-link" href={arabic ? "/?lang=ar" : "/"}>{arabic ? "→" : "←"} {t.back}</Link>
          <p className="eyebrow">{t.eyebrow}</p>
          <h1>{unitView ? t.unitTitle : t.title}</h1>
          <p className="page-intro">{unitView ? t.unitIntro : t.intro}</p>
        </div>
        {user.data?.roles.includes("MAIL_OFFICE") && <Link className="primary-button" href={arabic ? "/registre/nouveau?lang=ar" : "/registre/nouveau"}>{t.create}</Link>}
      </div>
      {arabic && <p className="language-preview" role="status">{t.preview}</p>}
      {user.data && (user.data.roles.includes("UNIT_MANAGER") || user.data.roles.includes("CASE_OFFICER")) &&
        <nav className="document-actions" aria-label={t.views}>
          <Link href={personalHref} aria-current={!unitView ? "page" : undefined}>{t.title}</Link>
          <Link href={unitHref} aria-current={unitView ? "page" : undefined}>{t.unitTitle}</Link>
        </nav>}

      {result.state === "ready" && <RegistryFilters path="/registre" statuses={incomingStatuses}
        statusTitle={t.status} secondary={{ name: "priority", label: t.priority, options: priorityText }} filters={filters} fixed={displayFilter}
        formatStatus={statusText} labels={{ form: t.form, allStatuses: t.allStatuses, allSecondary: t.allPriorities, submit: t.filter, clear: t.clear }} />}
      {result.state !== "ready" ? (
        <section className="empty-state" aria-live="polite">
          <span className="empty-icon" aria-hidden="true">⌁</span>
          <h2>{accessMessage?.title}</h2>
          <p>{accessMessage?.description}</p>
          {result.state === "unauthenticated" && <a className="secondary-button" href={`/api/auth/login?returnTo=${encodeURIComponent(personalHref)}`}>{t.login}</a>}
        </section>
      ) : items.length === 0 ? (
        <section className="empty-state" aria-live="polite">
          <span className="empty-icon" aria-hidden="true">✓</span>
          <h2>{page > 1 ? t.emptyPage : t.empty}</h2>
          <p>{Object.keys(activeFilters).length ? t.tryFilters : unitView ? t.emptyUnit : t.emptyPersonal}</p>
        </section>
      ) : (
        <section className="registry-table" aria-labelledby="registry-title">
          <div className="table-toolbar"><h2 id="registry-title">{items.length} {t.count}</h2></div>
          <div className="table-scroll"><table><thead><tr><th>{t.reference}</th><th>{t.subject}</th><th>{t.content}</th><th>{t.reception}</th><th>{t.priority}</th><th>{t.status}</th><th>{t.information}</th></tr></thead><tbody>{items.map((item) => <tr key={item.id}><td><strong><bdi>{item.reference}</bdi></strong></td><td>{item.subject}<small>{item.summary ?? t.noSummary}</small></td><td>{item.scan_archived_at && item.scan_document_id ? <div className="document-actions"><a href={`/api/documents/${encodeURIComponent(item.scan_document_id)}`} target="_blank" rel="noopener noreferrer">{t.showPdf}</a><a href={`/api/documents/${encodeURIComponent(item.scan_document_id)}?download=1`}>{t.download}</a></div> : t.noScan}</td><td>{new Date(item.received_at).toLocaleDateString(arabic ? "ar" : "fr-FR")}</td><td><span className={`priority-pill ${item.priority.toLowerCase()}`}>{priorityText[item.priority] ?? item.priority}</span></td><td>{statusText(item.status)}</td><td><Link className="secondary-button" href={`/registre/${item.id}${arabic ? "?lang=ar" : ""}`} prefetch={false}>{t.moreInfo}</Link></td></tr>)}</tbody></table></div>
        </section>
      )}
      {result.state === "ready" && <RegistryPagination path="/registre" filters={{ ...filters, ...displayFilter }}
        page={page} hasNext={result.items.length > registryPageSize} empty={!items.length} label={t.pages}
        labels={{ previous: t.previousPage, page: t.page, next: t.nextPage, first: t.firstPage }} />}
    </main>
  );
}
