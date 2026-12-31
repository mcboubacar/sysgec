import Link from "next/link";
import { getContributionResponses } from "../lib/api";
import styles from "./contribution-responses.module.css";
import { documentTranslations } from "../lib/document-translations";
import type { UiLocale } from "../lib/locale-url";

const pageSize = 10;

export async function ContributionResponses({ id, token, pageParam, listQuery, locale = "fr" }: {
  id: string;
  token?: string;
  pageParam?: string | string[];
  listQuery?: string;
  locale?: UiLocale;
}) {
  const t = documentTranslations[locale];
  const dateFormat = new Intl.DateTimeFormat(locale === "ar" ? "ar" : "fr-FR", { dateStyle: "medium", timeStyle: "short" });
  const requestedPage = typeof pageParam === "string" && /^\d+$/.test(pageParam) ? Number(pageParam) : 1;
  const page = requestedPage >= 1 && requestedPage <= Math.floor(2_147_483_647 / pageSize)
    ? requestedPage
    : 1;
  const result = await getContributionResponses(id, token, (page - 1) * pageSize, pageSize + 1);
  if (result.state === "unauthenticated" || (result.state === "ready" && page === 1 && result.data.length === 0)) {
    return null;
  }
  const href = (pageNumber: number) => {
    const query = new URLSearchParams(listQuery);
    query.set("contributions", String(pageNumber));
    return `?${query}#reponses-contributions`;
  };

  return (
    <section className="panel notice-panel" id="reponses-contributions" aria-labelledby="contribution-responses-title" lang={locale} dir={locale === "ar" ? "rtl" : "ltr"}>
      <h2 id="contribution-responses-title">{t.responses}</h2>
      {result.state === "ready" ? (
        <>
          {result.data.length > 0 ? (
            <ol className={styles.responses}>
              {result.data.slice(0, pageSize).map((response) => (
                <li key={response.id}>
                  <div className={styles.metadata}>
                    <strong>{response.unit_name}</strong>
                    {response.completed_at && (
                      <time dateTime={response.completed_at}>
                        {dateFormat.format(new Date(response.completed_at))}
                      </time>
                    )}
                  </div>
                  <p>{response.response_text}</p>
                </li>
              ))}
            </ol>
          ) : <p>{t.noResponsesPage}</p>}
          {(page > 1 || result.data.length > pageSize) && (
            <nav className={styles.metadata} aria-label={t.responsePages}>
              {page > 1 && <Link href={href(page - 1)} prefetch={false}>{t.previousResponses}</Link>}
              <span>{t.page} {page}</span>
              {result.data.length > pageSize && <Link href={href(page + 1)} prefetch={false}>{t.nextResponses}</Link>}
            </nav>
          )}
        </>
      ) : <p>{t.responsesUnavailable}</p>}
    </section>
  );
}
