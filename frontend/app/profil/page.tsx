import Link from "next/link";
import { getCurrentUser } from "../../lib/api";
import { roleLabel } from "../../lib/roles";
import { getAccessToken } from "../../lib/session";
import { profileTranslations } from "../../lib/admin-translations";
import { withUiLocale } from "../../lib/locale-url";

export default async function ProfilePage({ searchParams }: { searchParams: Promise<{ lang?: string }> }) {
  const locale = (await searchParams).lang === "ar" ? "ar" : "fr";
  const t = profileTranslations[locale];
  const result = await getCurrentUser(await getAccessToken());
  return <main className="registry-page" lang={locale} dir={locale === "ar" ? "rtl" : "ltr"}><Link className="back-link" href={withUiLocale("/", locale)}>{locale === "ar" ? "→" : "←"} {t.back}</Link><div className="registry-header"><div><p className="eyebrow">{t.eyebrow}</p><h1>{t.title}</h1><p className="page-intro">{t.intro}</p></div></div>
    {result.state === "unauthenticated" ? <section className="empty-state"><h2>{t.login}</h2><p>{t.loginMessage}</p><a className="secondary-button" href={`/api/auth/login?returnTo=${encodeURIComponent(withUiLocale("/profil", locale))}`}>{t.loginButton}</a></section> : result.state === "error" ? <section className="empty-state"><h2>{t.unavailable}</h2><p>{result.message}</p></section> : <><section className="detail-grid"><article className="panel"><p className="eyebrow">{t.identity}</p><dl><dt>{t.name}</dt><dd dir="auto">{result.data!.display_name}</dd><dt>{t.email}</dt><dd dir="auto">{result.data!.email}</dd><dt>{t.identifier}</dt><dd dir="ltr">{result.data!.subject}</dd></dl></article><article className="panel"><p className="eyebrow">{t.roles}</p><ul className="role-list">{result.data!.roles.map((role) => <li key={role} title={role}>{roleLabel(role, locale)}</li>)}</ul></article></section><a className="secondary-button" href="/api/auth/logout">{t.logout}</a></>}
  </main>;
}
