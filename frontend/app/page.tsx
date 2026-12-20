import Image from "next/image";
import Link from "next/link";
import { getCurrentUser, getDashboard, getNotifications } from "../lib/api";
import { getAccessToken } from "../lib/session";
import { redirect } from "next/navigation";

export const dynamic = "force-dynamic";

export default async function Home() {
  const token = await getAccessToken();
  const userResult = await getCurrentUser(token);
  if (userResult.state !== "ready") redirect("/connexion");
  const dashboardResult = await getDashboard(token);
  const notificationsResult = await getNotifications(token);
  const dashboard = dashboardResult.state === "ready" ? dashboardResult.data : null;
  const unreadNotifications = notificationsResult.state === "ready"
    ? notificationsResult.data.filter((notification) => notification.read_at === null).length
    : 0;
  const displayName = userResult.data.display_name;
  const initials = displayName.split(/\s+/).map((part) => part[0]).join("").slice(0, 2).toUpperCase();
  const closed = (dashboard?.closed_with_reply ?? 0) + (dashboard?.closed_without_reply ?? 0);
  const canInitiateOutgoing = userResult.data.roles.some((role) => ["MAIL_OFFICE", "UNIT_MANAGER", "CASE_OFFICER"].includes(role));
  return (
    <>
      <a className="skip-link" href="#contenu">Aller au contenu</a>
      <div className="shell">
        <aside className="sidebar" aria-label="Navigation principale">
          <div className="brand">
            <Link className="brand-identity" href="/" aria-label="MCB — SYSGEC">
              <Image src="/MCB_logo.png" alt="MCB — Building The Digital Future" width={290} height={97} priority />
            </Link>
            <div className="brand-product">
              <strong>SYSGEC</strong>
              <span>Courrier administratif</span>
            </div>
          </div>
          <nav>
            <a className="nav-item active" href="#tableau-de-bord" aria-current="page">Tableau de bord</a>
            <Link className="nav-item" href="/registre">Courrier entrant</Link>
            <Link className="nav-item" href="/bannettes">Mes courriers à traiter</Link>
            <Link className="nav-item" href="/sortant">Courrier sortant</Link>
            <Link className="nav-item" href="/archives">Archives</Link>
            <Link className="nav-item" href="/notifications">Notifications <span className="nav-count">{unreadNotifications}</span></Link>
            {(userResult.data.roles.includes("FUNCTIONAL_ADMIN") || userResult.data.roles.includes("SYSTEM_ADMIN")) && <Link className="nav-item" href="/administration">Administration</Link>}
          </nav>
          <div className="sidebar-footer">
            <span className="status-dot" aria-hidden="true" /> Services opérationnels
            <small>Dernière synchronisation · à l’instant</small>
          </div>
        </aside>

        <main id="contenu" className="main-content">
          <header className="topbar">
            <div>
              <p className="eyebrow">Lundi 14 décembre 2026</p>
              <h1>Bonjour, {displayName}</h1>
            </div>
            <div className="top-actions">
              <Link className="icon-button" href="/recherche" aria-label="Rechercher un courrier">⌕</Link>
              <Link className="profile" href="/profil" aria-label="Ouvrir mon profil">
                <span className="avatar">{initials}</span>
                <span className="profile-name">{displayName}</span>
                <span aria-hidden="true">⌄</span>
              </Link>
              <a className="logout-button" href="/api/auth/logout">Déconnexion</a>
            </div>
          </header>

          <section className="welcome-panel" aria-labelledby="welcome-title">
            <div>
              <p className="eyebrow warm">Vue d’ensemble</p>
              <h2 id="welcome-title">Suivi du courrier</h2>
              <p>Retrouvez les dossiers à traiter et les échéances qui appellent votre attention.</p>
            </div>
            <div className="welcome-actions">
              <><Link className="primary-button" href="/registre">Courrier entrant</Link><Link className="secondary-button light" href="/sortant">Courrier sortant</Link>{canInitiateOutgoing && <Link className="secondary-button light" href="/sortant/nouveau">Initier un courrier</Link>}</>
            </div>
          </section>

          <section className="metrics" aria-label="Indicateurs du jour">
            <article className="metric-card"><span>À ventiler</span><strong>{dashboard?.to_route ?? "—"}</strong><small>Dans votre périmètre</small></article>
            <article className="metric-card"><span>En traitement</span><strong>{dashboard?.in_progress ?? "—"}</strong><small>Dans votre périmètre</small></article>
            <article className="metric-card alert"><span>Échéances dépassées</span><strong>{dashboard?.overdue ?? "—"}</strong><small className="negative">À traiter en priorité</small></article>
            <Link className="metric-card metric-card-link" href="/sortant"><span>Courriers départ</span><strong>{dashboard?.sent ?? "—"}</strong><small>Dans votre périmètre</small></Link>
          </section>

          <div className="content-grid">
            <section className="panel activity-panel" id="bannettes" aria-labelledby="activity-title">
              <div className="panel-heading">
                <div><p className="eyebrow">À traiter maintenant</p><h2 id="activity-title">Mes priorités</h2></div>
                <Link href="/bannettes">Voir tout</Link>
              </div>
              <div className="priority-list">
                <p className="dashboard-note">Les affectations et échéances sont filtrées selon votre rôle et votre unité.</p>
                <Link className="priority-row" href="/bannettes"><span className="priority-mark urgent" /><span><strong>Ouvrir mes courriers à traiter</strong><small>Consulter les dossiers qui vous sont affectés.</small></span><time>Voir</time></Link>
              </div>
            </section>

            <section className="panel flow-panel" id="registre" aria-labelledby="flow-title">
              <div className="panel-heading"><div><p className="eyebrow">Activité récente</p><h2 id="flow-title">Le flux du courrier</h2></div><span className="period">Cette semaine ⌄</span></div>
              <div className="flow-visual" aria-label="Répartition des courriers par étape">
                <div className="flow-ring"><strong>{dashboard?.received ?? "—"}</strong><span>reçus</span></div>
                <div className="legend"><span><i className="legend-dot blue" />Réception <b>{dashboard?.received ?? "—"}</b></span><span><i className="legend-dot teal" />Traitement <b>{dashboard?.in_progress ?? "—"}</b></span><span><i className="legend-dot copper" />Validation <b>{dashboard?.to_approve ?? "—"}</b></span><span><i className="legend-dot pale" />Clôture <b>{closed}</b></span></div>
              </div>
            </section>
          </div>

          <section className="panel notice-panel" id="notifications" aria-labelledby="notice-title">
            <div className="panel-heading"><div><p className="eyebrow">Notifications récentes</p><h2 id="notice-title">Dernières notifications</h2></div><Link href="/notifications">Tout afficher</Link></div>
            <div className="notice-list"><p><span className="notice-icon">↗</span><span><strong>Vos notifications sont personnelles</strong><small>Consultez la liste complète pour voir les dernières actions.</small></span></p><p><span className="notice-icon copper-icon">!</span><span><strong>{dashboard?.to_sign ?? 0} courrier(s) attendent une signature</strong><small>Indicateur calculé pour votre périmètre.</small></span></p></div>
          </section>
        </main>
      </div>
    </>
  );
}
