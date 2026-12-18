import Link from "next/link";
import type { ReactNode } from "react";

export function PortalPage({ eyebrow, title, intro, children }: { eyebrow: string; title: string; intro: string; children: ReactNode }) {
  return <main className="registry-page">
    <Link className="back-link" href="/">← Tableau de bord</Link>
    <div className="registry-header"><div><p className="eyebrow">{eyebrow}</p><h1>{title}</h1><p className="page-intro">{intro}</p></div></div>
    {children}
  </main>;
}

export function AccessState({ title, message }: { title: string; message: string }) {
  return <section className="empty-state" aria-live="polite"><span className="empty-icon" aria-hidden="true">⌁</span><h2>{title}</h2><p>{message}</p><a className="secondary-button" href="/api/auth/login">Se connecter</a></section>;
}
