import Link from "next/link";
import type { ReactNode } from "react";

export function PortalPage({ eyebrow, title, intro, children, backLabel = "Tableau de bord", language = "fr" }: {
  eyebrow: string; title: string; intro: string; children: ReactNode; backLabel?: string; language?: "fr" | "ar";
}) {
  return <main className="registry-page" lang={language} dir={language === "ar" ? "rtl" : "ltr"}>
    <Link className="back-link" href={language === "ar" ? "/?lang=ar" : "/"}>{language === "ar" ? "→" : "←"} {backLabel}</Link>
    <div className="registry-header"><div><p className="eyebrow">{eyebrow}</p><h1>{title}</h1><p className="page-intro">{intro}</p></div></div>
    {children}
  </main>;
}

export function AccessState({ title, message, returnTo, loginLabel = "Se connecter" }: {
  title: string; message: string; returnTo?: string; loginLabel?: string;
}) {
  const loginHref = returnTo ? `/api/auth/login?returnTo=${encodeURIComponent(returnTo)}` : "/api/auth/login";
  return <section className="empty-state" aria-live="polite"><span className="empty-icon" aria-hidden="true">⌁</span><h2>{title}</h2><p>{message}</p><a className="secondary-button" href={loginHref}>{loginLabel}</a></section>;
}
