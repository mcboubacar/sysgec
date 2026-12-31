import Link from "next/link";
import { workflowActions } from "../../components/correspondence-history";
import { AccessState } from "../../components/portal-page";
import { RegistryPagination } from "../../components/registry-controls";
import { getMyTaskHistory, type TaskHistoryEntry } from "../../lib/api";
import { registryPageSize as pageSize, registryUrl, statusLabel, type RegistryQuery } from "../../lib/registry";
import { getAccessToken } from "../../lib/session";
import { basketTranslations, taskHistoryTranslations } from "../../lib/basket-translations";
import { arabicWorkflowActions } from "../../lib/document-translations";
import { withUiLocale, type UiLocale } from "../../lib/locale-url";
import { arabicStatusLabels } from "../../lib/search-translations";
import styles from "./bannettes.module.css";

const historyUrl = "/bannettes?vue=historique";
const dateFormat = new Intl.DateTimeFormat("fr-FR", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "UTC",
});
const actionOptions = Object.entries(workflowActions).sort((a, b) => a[1].localeCompare(b[1], "fr"));

function filterValues(params: RegistryQuery) {
  const value = (name: string) => typeof params[name] === "string" ? params[name].trim() : "";
  return {
    date_from: value("date_from"),
    date_to: value("date_to"),
    reference: value("reference"),
    action: value("action"),
    destination: value("destination"),
  };
}

function HistoryFilters({ filters, locale }: { filters: ReturnType<typeof filterValues>; locale: UiLocale }) {
  const t = taskHistoryTranslations[locale];
  const actionLabels = locale === "ar" ? arabicWorkflowActions : workflowActions;
  return (
    <form
      key={registryUrl("/bannettes", filters, 1)}
      className={`registry-filters ${styles.filters}`}
      action="/bannettes"
      method="get"
      aria-label={t.filter}
    >
      <input type="hidden" name="vue" value="historique" />
      {locale === "ar" && <input type="hidden" name="lang" value="ar" />}
      <label className="registry-filter-field">
        {t.from}
        <input type="date" name="date_from" defaultValue={filters.date_from} />
      </label>
      <label className="registry-filter-field">
        {t.to}
        <input type="date" name="date_to" defaultValue={filters.date_to} />
      </label>
      <label className={`registry-filter-field ${styles.wide}`}>
        {t.reference}
        <input name="reference" maxLength={100} defaultValue={filters.reference} placeholder={t.referenceHint} />
      </label>
      <div className={`registry-filter-field ${styles.wide}`}>
        <label htmlFor="history-action">{t.action}</label>
        <select id="history-action" name="action" defaultValue={filters.action}>
          <option value="">{t.allActions}</option>
          {actionOptions.map(([code, label]) => <option key={code} value={code}>{actionLabels[code] ?? label}</option>)}
        </select>
      </div>
      <label className="registry-filter-field">
        {t.destination}
        <input name="destination" maxLength={300} defaultValue={filters.destination} />
      </label>
      <div className={styles.buttons}>
        <button type="submit" className="primary-button dark">{t.submit}</button>
        <a className="secondary-button" href={withUiLocale(historyUrl, locale)}>{t.reset}</a>
      </div>
    </form>
  );
}

function HistoryReference({ entry, locale }: { entry: TaskHistoryEntry; locale: UiLocale }) {
  if (!entry.reference) return taskHistoryTranslations[locale].outside;
  if (!entry.correspondence_id) return entry.reference;

  const id = encodeURIComponent(entry.correspondence_id);
  const href = entry.correspondence_type === "INCOMING" ? `/registre/${id}` : `/sortant?ouvrir=1&courrier=${id}`;
  return <Link className={styles.reference} href={withUiLocale(href, locale)} prefetch={false}>{entry.reference}</Link>;
}

function HistoryTable({ entries, locale }: { entries: TaskHistoryEntry[]; locale: UiLocale }) {
  const t = taskHistoryTranslations[locale];
  return (
    <section className="registry-table">
      <div className="table-toolbar"><h2 id="history-heading">{t.heading}</h2></div>
      <div className="table-scroll" role="region" aria-labelledby="history-heading" tabIndex={0}>
        <table className={styles.history} aria-labelledby="history-heading">
          <thead>
            <tr>
              <th scope="col" aria-sort="descending">{t.date}</th>
              <th scope="col">{t.reference}</th>
              <th scope="col">{t.action}</th>
              <th scope="col">{t.destination}</th>
              <th scope="col">{t.current}</th>
            </tr>
          </thead>
          <tbody>
            {entries.map((entry) => (
              <tr key={entry.id}>
                <td><time dateTime={entry.created_at}>{locale === "ar" ? new Intl.DateTimeFormat("ar", { dateStyle: "medium", timeStyle: "short", timeZone: "UTC" }).format(new Date(entry.created_at)) : dateFormat.format(new Date(entry.created_at))}</time></td>
                <td>
                  <HistoryReference entry={entry} locale={locale} />
                  <small>{entry.correspondence_type === "INCOMING" ? t.incoming : t.outgoing}</small>
                </td>
                <td>{locale === "ar" ? arabicWorkflowActions[entry.action] ?? t.unknown : workflowActions[entry.action] ?? entry.action}</td>
                <td>{entry.destination ?? t.unknownDestination}</td>
                <td>{entry.status ? locale === "ar" ? arabicStatusLabels[entry.status] ?? t.unknown : statusLabel(entry.status) : t.unknown}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export async function TaskHistory({ params, page, locale }: { params: RegistryQuery; page: number; locale: UiLocale }) {
  const t = taskHistoryTranslations[locale];
  const filters = filterValues(params);
  const result = await getMyTaskHistory(await getAccessToken(), (page - 1) * pageSize, pageSize + 1, filters);
  if (result.state === "unauthenticated") {
    return result.status === 403 ? (
      <section className="empty-state">
        <h2>{t.denied}</h2>
        <p>{t.deniedMessage}</p>
      </section>
    ) : (
      <AccessState
        title={t.login}
        message={t.loginMessage}
        loginLabel={basketTranslations[locale].loginButton}
        returnTo={withUiLocale(historyUrl, locale)}
      />
    );
  }

  const filtered = Object.values(filters).some(Boolean);
  return (
    <>
      <HistoryFilters filters={filters} locale={locale} />
      {result.state !== "ready" ? (
        <section className="empty-state" role="alert">
          {result.status === 422 ? (
            <>
              <h2>{t.invalid}</h2>
              <p>{filters.date_to && filters.date_from > filters.date_to
                ? t.datesInvalid
                : t.criteriaInvalid}</p>
            </>
          ) : (
            <><h2>{t.unavailable}</h2><p>{t.retry}</p></>
          )}
        </section>
      ) : (
        <>
          {result.data.length ? <HistoryTable entries={result.data.slice(0, pageSize)} locale={locale} /> : (
            <section className="empty-state">
              <h2>{page > 1 ? t.emptyPage : filtered ? t.emptyFilter : t.empty}</h2>
              <p>{page > 1 ? t.emptyPageMessage : filtered ? t.emptyFilterMessage : t.emptyMessage}</p>
            </section>
          )}
          <RegistryPagination
            label={t.pages}
            path="/bannettes"
            filters={{ vue: "historique", ...filters, ...(locale === "ar" ? { lang: "ar" } : {}) }}
            page={page}
            hasNext={result.data.length > pageSize}
            empty={result.data.length === 0}
            labels={{ previous: t.previous, page: t.page, next: t.next, first: t.first }}
          />
        </>
      )}
    </>
  );
}
