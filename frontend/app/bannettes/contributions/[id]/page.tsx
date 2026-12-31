import Link from "next/link";
import { AccessState } from "../../../../components/portal-page";
import { WorkflowForm } from "../../../../components/workflow-form";
import { getContribution } from "../../../../lib/api";
import { getAccessToken } from "../../../../lib/session";
import styles from "../../bannettes.module.css";
import { contributionFormTranslations } from "../../../../lib/form-translations";
import { withUiLocale } from "../../../../lib/locale-url";

const dateFormat = new Intl.DateTimeFormat("fr-FR", { dateStyle: "medium", timeStyle: "short" });

export default async function ContributionPage({ params, searchParams }: {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ error?: string; lang?: string }>;
}) {
  const { id } = await params;
  const { error, lang } = await searchParams;
  const locale = lang === "ar" ? "ar" : "fr";
  const t = contributionFormTranslations[locale];
  const result = await getContribution(id, await getAccessToken());

  return (
    <main className="registry-page" lang={locale} dir={locale === "ar" ? "rtl" : "ltr"}>
      <Link className="back-link" href={withUiLocale("/bannettes", locale)}>{locale === "ar" ? "→" : "←"} {t.back}</Link>
      {result.state === "ready" ? (
        <>
          <div className="registry-header">
            <div>
              <h1>{t.title}</h1>
              <p className="page-intro">{result.data.reference} · {result.data.subject}</p>
            </div>
          </div>
          <section className="panel" aria-labelledby="request-title">
            <h2 id="request-title">{t.expected}</h2>
            <p className={styles.request} dir="auto">{result.data.request_text}</p>
            <p>
              {result.data.due_at
                ? <>{t.due} <time dateTime={result.data.due_at}>{locale === "ar" ? new Intl.DateTimeFormat("ar", { dateStyle: "medium", timeStyle: "short" }).format(new Date(result.data.due_at)) : dateFormat.format(new Date(result.data.due_at))}</time></>
                : t.noDue}
            </p>
          </section>
          {error && (
            <p role="alert">{error === "409"
              ? t.changed
              : error === "422"
                ? t.invalid
                : t.error}</p>
          )}
          <WorkflowForm id={id} version={result.data.row_version} command="complete-contribution" label={t.submit} locale={locale}>
            <label>{t.response}<textarea name="response_text" rows={6} maxLength={20000} required dir="auto" /></label>
          </WorkflowForm>
        </>
      ) : result.status === 403 ? (
        <section className="empty-state">
          <h1>{t.denied}</h1>
          <p>{t.deniedMessage}</p>
        </section>
      ) : result.state === "unauthenticated" ? (
        <AccessState
          title={t.login}
          message={t.loginMessage}
          loginLabel={t.loginButton}
          returnTo={withUiLocale(`/bannettes/contributions/${encodeURIComponent(id)}`, locale)}
        />
      ) : (
        <section className="empty-state">
          <h1>{t.unavailable}</h1>
          <p>{result.message}</p>
        </section>
      )}
    </main>
  );
}
