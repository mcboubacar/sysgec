import Link from "next/link";
import { RegistryPagination } from "../../components/registry-controls";
import { AccessState, PortalPage } from "../../components/portal-page";
import { getCurrentUser, getUnits, searchCorrespondences, type SearchMode } from "../../lib/api";
import { filterValue, registryPage, statusLabel, type RegistryQuery } from "../../lib/registry";
import { getAccessToken } from "../../lib/session";
import { arabicStatusLabels, searchTranslations } from "../../lib/search-translations";
const pageSize = 20;
const fields = ["reference", "external_reference", "subject", "keyword", "sender", "recipient", "unit_id",
  "letter_date", "received_date", "dispatched_date"] as const;
const searchModes = ["all", "metadata", "documents"];
const sorts = ["relevance", "recent", "oldest"];
const types = ["INCOMING", "OUTGOING"];
const priorities = ["NORMAL", "HIGH", "URGENT"];
const levels = ["NORMAL", "RESTRICTED", "CONFIDENTIAL", "HIGHLY_CONFIDENTIAL"];
const statuses = ["REGISTERED", "PENDING_ROUTING", "ASSIGNED", "IN_PROGRESS", "PENDING_CONTRIBUTION",
  "PENDING_REPLY", "CLOSED_WITH_REPLY", "CLOSED_WITHOUT_REPLY", "DRAFT", "PENDING_APPROVAL",
  "RETURNED", "APPROVED", "PENDING_SIGNATURE", "SIGNED", "DISPATCHED", "CLOSED", "CANCELLED"];

function selectOptions(values: string[], label: (value: string) => string = (value) => value) {
  return values.map((value) => <option key={value} value={value}>{label(value)}</option>);
}

export default async function SearchPage({ searchParams }: { searchParams: Promise<RegistryQuery> }) {
  const params = await searchParams;
  const arabic = params.lang === "ar";
  const t = searchTranslations[arabic ? "ar" : "fr"];
  const searchPath = arabic ? "/recherche?lang=ar" : "/recherche";
  const statusText = (status: string) => arabic ? arabicStatusLabels[status] ?? statusLabel(status) : statusLabel(status);
  const token = await getAccessToken();
  const user = await getCurrentUser(token);
  const denied = user.state === "ready" ? !user.data.access.search : user.status === 403;
  if (denied || user.state !== "ready") {
    return <PortalPage eyebrow={t.eyebrow} title={t.title} intro={t.accessIntro} backLabel={t.back} language={arabic ? "ar" : "fr"}>
      {denied ? <section className="empty-state"><h2>{t.denied}</h2><p>{t.deniedMessage}</p></section>
        : user.state === "error" ? <p role="alert">{user.message}</p>
        : <AccessState title={t.login} message={t.loginMessage} returnTo={searchPath} loginLabel={t.loginButton} />}
    </PortalPage>;
  }
  const filters: Record<string, string> = {
    q: typeof params.q === "string" ? params.q.trim() : "",
    mode: filterValue(params.mode, searchModes) || "all",
    sort: filterValue(params.sort, sorts) || "relevance",
    correspondence_type: filterValue(params.correspondence_type, types),
    priority: filterValue(params.priority, priorities),
    confidentiality: filterValue(params.confidentiality, levels),
    status: filterValue(params.status, statuses),
  };
  for (const field of fields) {
    filters[field] = typeof params[field] === "string" ? params[field].trim() : "";
  }
  const page = registryPage(params.page);
  const criteria = Object.entries(filters).some(([key, value]) => value && !["mode", "sort"].includes(key));
  const valid = filters.q.length <= 200 && (filters.q.length === 0 || filters.q.length >= 2)
    && !(filters.mode === "documents" && !filters.q);
  const units = await getUnits(token);
  const query = Object.fromEntries(Object.entries(filters).filter(([, value]) => value));
  const result = criteria && valid ? await searchCorrespondences(token, {
    ...query, offset: String((page - 1) * pageSize), limit: String(pageSize + 1),
  }) : null;
  const items = result?.state === "ready" ? result.data.slice(0, pageSize) : [];
  const hasNext = result?.state === "ready" && result.data.length > pageSize;
  const field = (key: string, label: string, type = "text") => <label className="search-field">
    {label}<input name={key} type={type} defaultValue={filters[key]} maxLength={type === "text" ? 200 : undefined} />
  </label>;
  return <main className="registry-page" lang={arabic ? "ar" : "fr"} dir={arabic ? "rtl" : "ltr"}>
    <Link className="back-link" href={arabic ? "/?lang=ar" : "/"}>{arabic ? "→" : "←"} {t.back}</Link>
    <div className="registry-header"><div><p className="eyebrow">{t.eyebrow}</p><h1>{t.title}</h1>
      <p className="page-intro">{t.intro}</p></div></div>
    {arabic && <p className="language-preview" role="status">{t.preview}</p>}
    <form className="search-form" method="get" role="search">
      {arabic && <input type="hidden" name="lang" value="ar" />}
      <div className="search-grid">
        <label className="search-field search-wide">{t.term}
          <input name="q" type="search" defaultValue={filters.q} minLength={2} maxLength={200}
            placeholder={t.termPlaceholder} />
        </label>
        <label className="search-field">{t.mode}
          <select name="mode" defaultValue={filters.mode}>{selectOptions(searchModes, (value) => t[value as SearchMode])}</select>
        </label>
        <label className="search-field">{t.sort}
          <select name="sort" defaultValue={filters.sort}>
            <option value="relevance">{t.relevance}</option><option value="recent">{t.recent}</option>
            <option value="oldest">{t.oldest}</option>
          </select>
        </label>
      </div>
      <details className="search-more" open={Object.keys(query).some((key) => !["q", "mode", "sort"].includes(key))}>
        <summary>{t.more}</summary>
        <div className="search-grid">
          {field("reference", t.reference)}
          {field("external_reference", t.externalReference)}
          {field("subject", t.subject)}
          {field("keyword", t.keyword)}
          {field("sender", t.sender)}
          {field("recipient", t.recipient)}
          <label className="search-field">{t.type}<select name="correspondence_type" defaultValue={filters.correspondence_type}>
            <option value="">{t.allTypes}</option><option value="INCOMING">{t.incoming}</option><option value="OUTGOING">{t.outgoing}</option>
          </select></label>
          <label className="search-field">{t.unit}<select name="unit_id" defaultValue={filters.unit_id}>
            <option value="">{t.allUnits}</option>{units.state === "ready" && units.data.map((unit) =>
              <option key={unit.id} value={unit.id}>{unit.name}</option>)}
          </select></label>
          <label className="search-field">{t.priority}<select name="priority" defaultValue={filters.priority}>
            <option value="">{t.allPriorities}</option>{selectOptions(priorities, (value) =>
              ({ NORMAL: t.normalPriority, HIGH: t.highPriority, URGENT: t.urgentPriority })[value as "NORMAL" | "HIGH" | "URGENT"])}
          </select></label>
          <label className="search-field">{t.confidentiality}<select name="confidentiality" defaultValue={filters.confidentiality}>
            <option value="">{t.allLevels}</option>{selectOptions(levels, (value) =>
              ({ NORMAL: t.normalLevel, RESTRICTED: t.restricted, CONFIDENTIAL: t.confidential,
                HIGHLY_CONFIDENTIAL: t.highlyConfidential })[value as "NORMAL" | "RESTRICTED" | "CONFIDENTIAL" | "HIGHLY_CONFIDENTIAL"])}
          </select></label>
          <label className="search-field">{t.status}<select name="status" defaultValue={filters.status}>
            <option value="">{t.allStatuses}</option>{selectOptions(statuses, statusText)}
          </select></label>
          {field("letter_date", t.letterDate, "date")}
          {field("received_date", t.receivedDate, "date")}
          {field("dispatched_date", t.dispatchedDate, "date")}
        </div>
      </details>
      <div className="search-actions"><button className="primary-button dark" type="submit">{t.submit}</button>
        <Link className="secondary-button" href={searchPath}>{t.clear}</Link></div>
      <p className="search-help">{t.help}</p>
    </form>
    {!criteria ? <section className="empty-state"><h2>{t.emptyTitle}</h2><p>{t.emptyMessage}</p></section>
      : !valid ? <section className="empty-state"><h2>{t.invalidTitle}</h2><p>{t.invalidMessage}</p></section>
      : result?.state === "unauthenticated" ? <AccessState title={t.login} message={t.expired} returnTo={searchPath} loginLabel={t.loginButton} />
      : result?.state === "error" ? <section className="empty-state"><h2>{t.unavailable}</h2><p>{result.message}</p></section>
      : items.length === 0 ? <section className="empty-state"><h2>{t.noResult}</h2><p>{t.noResultMessage}</p></section>
      : <><section className="registry-table" aria-label={t.results}><div className="table-toolbar"><h2>{t.resultsPage} {page}</h2></div>
        <div className="table-scroll"><table><thead><tr><th>{t.reference}</th><th>{t.subjectExcerpt}</th><th>{t.type}</th><th>{t.status}</th></tr></thead>
          <tbody>{items.map((item) => <tr key={item.correspondence_id}>
            <td><Link href={item.correspondence_type === "OUTGOING" ? `/sortant?ouvrir=1&courrier=${item.correspondence_id}` : `/registre/${item.correspondence_id}${arabic ? "?lang=ar" : ""}`}><strong><bdi>{item.reference}</bdi></strong></Link></td>
            <td>{item.subject}{item.snippet && <p className="search-result-summary"><span>{item.snippet_source === "document" ? t.document : t.record} · </span>{item.snippet}</p>}</td>
            <td>{item.correspondence_type === "INCOMING" ? t.incoming : t.outgoing}</td><td>{statusText(item.status)}</td>
          </tr>)}</tbody></table></div></section>
        <RegistryPagination path="/recherche" filters={arabic ? { ...filters, lang: "ar" } : filters} page={page} hasNext={hasNext} empty={false} label={t.pages}
          labels={{ previous: t.previousPage, page: t.page, next: t.nextPage, first: t.firstPage }} />
      </>}
  </main>;
}
