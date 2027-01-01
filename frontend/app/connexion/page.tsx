import Image from "next/image";
import Link from "next/link";
import { redirect } from "next/navigation";
import { getCurrentUser } from "../../lib/api";
import { getAccessToken } from "../../lib/session";
import { loginTranslations } from "../../lib/login-translations";
import { withUiLocale } from "../../lib/locale-url";

export const dynamic = "force-dynamic";

export default async function LoginPage({ searchParams }: { searchParams: Promise<{ lang?: string }> }) {
  const locale = (await searchParams).lang === "ar" ? "ar" : "fr";
  const t = loginTranslations[locale];
  const home = withUiLocale("/", locale);
  const user = await getCurrentUser(await getAccessToken());
  if (user.state === "ready") redirect(home);

  return (
    <main className="login-page" lang={locale} dir={locale === "ar" ? "rtl" : "ltr"}>
      <section className="login-card" aria-labelledby="login-title">
        <nav className="login-languages" aria-label={t.language}>
          <Link href="/connexion" hrefLang="fr" lang="fr" aria-current={locale === "fr" ? "page" : undefined}>Français</Link>
          <Link href="/connexion?lang=ar" hrefLang="ar" lang="ar" aria-current={locale === "ar" ? "page" : undefined}>العربية</Link>
        </nav>
        <Image src="/MCB_logo.png" alt="MCB — Building The Digital Future" width={290} height={97} priority />
        <p className="eyebrow">{t.eyebrow}</p>
        <h1 id="login-title">{t.title}</h1>
        <p>{t.intro}</p>
        {user.state === "unauthenticated" && user.status === 403 && (
          <p role="alert">{t.denied}</p>
        )}
        <a className="primary-button dark login-button" href={`/api/auth/login?returnTo=${encodeURIComponent(home)}`}>{t.button}</a>
        <small>{t.help}</small>
        <small>
          <Link href={withUiLocale("/presentation", locale)} hrefLang={locale}>
            {locale === "ar" ? "تعرّف على SYSGEC" : "Découvrir SYSGEC"} <span aria-hidden="true">{locale === "ar" ? "←" : "→"}</span>
          </Link>
        </small>
      </section>
    </main>
  );
}
