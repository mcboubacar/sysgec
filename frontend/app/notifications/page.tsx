import Link from "next/link";
import { getNotifications } from "../../lib/api";
import { getAccessToken } from "../../lib/session";
import { AccessState, PortalPage } from "../../components/portal-page";
import { markRead } from "./actions";
import { NOTIFICATIONS_PAGE_SIZE, notificationListUrl, notificationPage } from "./list-state";
import { MarkReadButton } from "./mark-read-button";
import { notificationTranslations } from "../../lib/notification-translations";
import { withUiLocale } from "../../lib/locale-url";
import { notificationContent } from "../../lib/notification-content";

export default async function NotificationsPage({ searchParams }: {
  searchParams: Promise<{ lecture?: string; unread_only?: string | string[]; page?: string | string[]; lang?: string }>;
}) {
  const { lecture, unread_only, page: pageParam, lang } = await searchParams;
  const locale = lang === "ar" ? "ar" : "fr";
  const t = notificationTranslations[locale];
  const unreadOnly = unread_only === "true";
  const page = notificationPage(pageParam);
  const result = await getNotifications(
    await getAccessToken(), unreadOnly, (page - 1) * NOTIFICATIONS_PAGE_SIZE, NOTIFICATIONS_PAGE_SIZE + 1,
  );
  const notifications = result.data?.slice(0, NOTIFICATIONS_PAGE_SIZE) ?? [];
  const hasNext = result.state === "ready" && result.data.length > NOTIFICATIONS_PAGE_SIZE;
  return (
    <PortalPage eyebrow={t.eyebrow} title={t.title} intro={t.intro} language={locale} backLabel={t.back}>
      <div lang={locale} dir={locale === "ar" ? "rtl" : "ltr"}>
      {locale === "ar" && <p className="language-preview" role="status">{t.preview}</p>}
      {result.state !== "unauthenticated" && (
        <nav className="notification-filters" aria-label={t.filters}>
          <Link className="filter-button" href={notificationListUrl(1, false, undefined, locale)} aria-current={unreadOnly ? undefined : "page"} prefetch={false}>
            {t.all}
          </Link>
          <Link className="filter-button" href={notificationListUrl(1, true, undefined, locale)} aria-current={unreadOnly ? "page" : undefined} prefetch={false}>
            {t.unread}
          </Link>
        </nav>
      )}
      {lecture === "inaccessible" && <p className="form-error" role="alert">{t.inaccessible}</p>}
      {lecture === "indisponible" && <p className="form-error" role="alert">{t.failed}</p>}
      {result.state === "unauthenticated" ? (
        <AccessState title={t.login} message={t.loginMessage} loginLabel={t.loginButton} returnTo={notificationListUrl(page, unreadOnly, undefined, locale)} />
      ) : result.state === "error" ? (
        <section className="empty-state"><h2>{t.unavailable}</h2><p>{result.message}</p></section>
      ) : notifications.length === 0 ? (
        <section className="empty-state">
          <span className="empty-icon" aria-hidden="true">✓</span>
          <h2>{page > 1 ? t.emptyPage : unreadOnly ? t.emptyUnread : t.empty}</h2>
          {page > 1 ? (
            <Link className="secondary-button" href={notificationListUrl(1, unreadOnly, undefined, locale)} prefetch={false}>
              {t.first}
            </Link>
          ) : (
            <p>{unreadOnly ? t.emptyUnreadMessage : t.emptyMessage}</p>
          )}
        </section>
      ) : (
        <section className="notice-panel panel">
          <div className="notice-list">
            {notifications.map((item) => {
              const content = notificationContent(item, locale);
              return (
              <article className="notice-card" key={item.id}>
                <span className="notice-icon" aria-hidden="true">↗</span>
                <div>
                  <strong lang={content.language} dir={content.language === "ar" ? "rtl" : "ltr"}>{content.title}</strong>
                  <p id={`notification-message-${item.id}`} lang={content.language} dir={content.language === "ar" ? "rtl" : "ltr"}>{content.message}</p>
                  <small>{new Date(item.created_at).toLocaleString(locale === "ar" ? "ar" : "fr-FR")}</small>
                  <small role="status">{item.read_at === null ? t.unreadStatus : t.readStatus}</small>
                  {["CONTRIBUTION_COMPLETED", "DUE_SOON", "OVERDUE", "READY_TO_DISPATCH"].includes(item.notification_type) && item.correspondence_id && (
                    <Link
                      className="secondary-button"
                      href={withUiLocale(item.notification_type === "READY_TO_DISPATCH"
                        ? `/sortant?ouvrir=1&courrier=${encodeURIComponent(item.correspondence_id)}`
                        : `/registre/${encodeURIComponent(item.correspondence_id)}`, locale)}
                      aria-describedby={`notification-message-${item.id}`}
                      prefetch={false}
                    >
                      {t.open}
                    </Link>
                  )}
                  {item.read_at === null && (
                    <form action={markRead}>
                      <input type="hidden" name="notification_id" value={item.id} />
                      {locale === "ar" && <input type="hidden" name="lang" value="ar" />}
                      {unreadOnly && <input type="hidden" name="unread_only" value="true" />}
                      {page > 1 && <input type="hidden" name="page" value={page} />}
                      <MarkReadButton descriptionId={`notification-message-${item.id}`} locale={locale} />
                    </form>
                  )}
                </div>
              </article>
            ); })}
          </div>
        </section>
      )}
      {result.state === "ready" && (page > 1 || hasNext) && (
        <nav className="notification-pagination" aria-label={t.pages}>
          {page > 1 && (
            <Link className="secondary-button" href={notificationListUrl(page - 1, unreadOnly, undefined, locale)} rel="prev" prefetch={false}>
              {t.previous}
            </Link>
          )}
          <span aria-current="page">{t.page} {page}</span>
          {hasNext && (
            <Link className="secondary-button" href={notificationListUrl(page + 1, unreadOnly, undefined, locale)} rel="next" prefetch={false}>
              {t.next}
            </Link>
          )}
        </nav>
      )}
      </div>
    </PortalPage>
  );
}
