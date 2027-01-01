import Image from "next/image";
import Link from "next/link";
import { type UiLocale } from "../../lib/locale-url";
import { presentationCopy } from "./copy";
import { Scenarios, Demo, DemoDraft } from "./interactions";
import { PresentationFilm } from "./presentation-film";
import styles from "./presentation.module.css";

const languages = [
  { locale: "fr", label: "Français" },
  { locale: "ar", label: "العربية" },
] as const;

function Brand({ label }: { label: string }) {
  return (
    <a className={styles.brand} href="#presentation" aria-label={label}>
      <svg width="42" height="40" viewBox="0 0 42 40" fill="none" aria-hidden="true">
        <path fill="#1556e5" d="M1 13 20 1Q21 0 22 1L41 13 21 25Z"/>
        <path fill="#80bcff" d="M8 13 21 5 34 13 21 21Z"/>
        <path fill="#0e368f" d="M1 16 21 28 41 16V34Q41 38 37 38H5Q1 38 1 34Z"/>
        <path fill="#2366f4" d="M1 16 36 38H5Q1 38 1 34Z"/>
      </svg>
      SYSGEC
    </a>
  );
}

function Illustration({ image, received, routed, archived }: {
  image: string; received: string; routed: string; archived: string;
}) {
  return (
    <div className={styles.art} aria-hidden="true">
      <svg className={styles.route} viewBox="0 0 620 530" fill="none">
        <path d="M92 115C-10 165 16 322 160 366S551 471 580 283C602 143 374 85 465 42C498 26 529 44 550 54" stroke="#6092ea" strokeWidth="2" strokeDasharray="6 7"/>
        <path d="m534 62 58-24-20 53-12-21-26-8Z" fill="#2965ed"/>
        <path d="m560 70 32-32-41 29-1 15Z" fill="#94bdff"/>
        <path d="m550 82 10-12 3 5Z" fill="#0c3ea7"/>
      </svg>
      <Image src={image} alt="" width={1254} height={1254}
        sizes="(max-width: 800px) 70vw, (max-width: 1350px) 34vw, 460px" preload />
      <span className={styles.received}>
        <svg viewBox="0 0 24 24"><path d="M3 5h18v14H3zM3 6l9 7 9-7"/></svg>{received}
      </span>
      <span className={styles.routed}>
        <svg viewBox="0 0 24 24"><circle cx="9" cy="7" r="4"/><path d="M2 21v-2a6 6 0 0 1 6-6h2a6 6 0 0 1 6 6v2M16 10l2 2 4-5"/></svg>{routed}
      </span>
      <span className={styles.done}>
        <svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/></svg>{archived}
      </span>
    </div>
  );
}

type LandingPageProps = {
  locale: UiLocale;
  languageLinks: Record<UiLocale, string>;
  loginHref?: string;
  assetPrefix?: string;
};

export function LandingPage({ locale, languageLinks, loginHref, assetPrefix = "" }: LandingPageProps) {
  const copy = presentationCopy[locale];
  const arabic = locale === "ar";
  const stepNumber = new Intl.NumberFormat(locale, { numberingSystem: arabic ? "arab" : "latn" });
  return (
    <div className={styles.page} id="presentation" lang={locale} dir={arabic ? "rtl" : "ltr"}>
      <a className="skip-link" href="#contenu">{copy.skip}</a>
      <header className={styles.header}>
        <div className={styles.wrap}>
          <Brand label={copy.brand} />
          <nav className={styles.sectionNav} aria-label={copy.nav}>
            <a href="#enjeux">{copy.challenges}</a>
            <a href="#parcours">{copy.process}</a>
            <a href="#demo">{copy.demoNav}</a>
          </nav>
          <div className={styles.headerActions}>
            <nav className={styles.languages} aria-label={copy.language} dir="ltr">
              {languages.map(({ locale: target, label }) => (
                <Link key={target} href={languageLinks[target]}
                  hrefLang={target} lang={target} aria-current={target === locale ? "page" : undefined}
                  scroll={false}>
                  {label}
                </Link>
              ))}
            </nav>
            {loginHref && <Link className={styles.login} href={loginHref} prefetch={false}>
              <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="7" r="4"/><path d="M4 21a8 7 0 0 1 16 0"/></svg>
              {copy.login}
            </Link>}
          </div>
        </div>
      </header>
      <main id="contenu">
        <section className={styles.hero}>
          <div className={styles.wrap}>
            <div className={styles.intro}>
              <p className={styles.category}>{copy.category}</p>
              <h1>{copy.title}</h1>
              <p className={styles.lead}>{copy.lead}</p>
              <div className={styles.actions}>
                <Demo label={copy.demo.request} />
                <a href="#video">{copy.watch}
                  <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3v17m-7-7 7 7 7-7"/></svg>
                </a>
              </div>
            </div>
            <Illustration image={`${assetPrefix}/courrier-sysgec.webp`} received={copy.received} routed={copy.routed} archived={copy.archived} />
          </div>
        </section>
        <Scenarios copy={{
          scenarios: copy.scenarios, challenges: copy.challenges, audience: copy.audience, problem: copy.problem,
        }} />
        <section className={styles.plan} id="parcours">
          <div className={styles.wrap}>
            <h2>{copy.stepsTitle}</h2>
            <ol>
              {copy.steps.map(([title, description], index) => (
                <li key={title}>
                  <span aria-hidden="true">{stepNumber.format(index + 1)}</span>
                  <h3>{title}</h3>
                  <p>{description}</p>
                </li>
              ))}
            </ol>
            <PresentationFilm locale={locale} assetPrefix={assetPrefix} title={copy.filmTitle} download={copy.filmDownload} />
          </div>
        </section>
        <section className={styles.contact} id="demo">
          <div className={styles.wrap}>
            <h2>{copy.contactTitle}</h2>
            <p>{copy.contactText}</p>
            <Demo label={copy.demo.request} />
          </div>
        </section>
      </main>
      <footer className={styles.wrap}><Brand label={copy.brand} /><a href="#presentation">{copy.top} <span aria-hidden="true">↑</span></a></footer>
      <DemoDraft key={locale} copy={copy.demo} />
    </div>
  );
}
