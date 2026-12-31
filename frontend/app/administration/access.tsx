import Link from "next/link";
import { AccessState } from "../../components/portal-page";
import { administrationAccessTranslations } from "../../lib/admin-translations";
import { withUiLocale, type UiLocale } from "../../lib/locale-url";

export function AdministrationAccess({ status, path, locale = "fr" }: { status?: number; path: string; locale?: UiLocale }) {
  const t = administrationAccessTranslations[locale];
  return status === 403
    ? <section className="empty-state"><h2>{t.denied}</h2><p>{t.deniedMessage}</p></section>
    : <AccessState title={t.login} message={t.loginMessage} loginLabel={t.loginButton} returnTo={withUiLocale(path, locale)} />;
}

export function AdministrationPagination({ path, page, hasNext, locale = "fr" }: { path: string; page: number; hasNext: boolean; locale?: UiLocale }) {
  if (page === 1 && !hasNext) return null;
  const t = administrationAccessTranslations[locale];
  return <nav aria-label={t.pages} className="notification-pagination">
    {page > 1 && <Link className="secondary-button" href={withUiLocale(`${path}?page=${page - 1}`, locale)} prefetch={false}>{t.previous}</Link>}
    <span>{t.page} {page}</span>
    {hasNext && <Link className="secondary-button" href={withUiLocale(`${path}?page=${page + 1}`, locale)} prefetch={false}>{t.next}</Link>}
  </nav>;
}

export function administrationPage(value?: string) {
  const page = Number(value);
  return Number.isInteger(page) && page > 0 && page <= 100_000 ? page : 1;
}
