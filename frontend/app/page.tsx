import Image from "next/image";
import Link from "next/link";
import { getCurrentUser, getDashboard, getNotifications, getUnreadCount } from "../lib/api";
import { getAccessToken } from "../lib/session";
import { redirect } from "next/navigation";
import { homeTranslations } from "../lib/home-translations";
import { notificationContent } from "../lib/notification-content";

export const dynamic = "force-dynamic";

export default async function Home({ searchParams }: { searchParams: Promise<{ lang?: string }> }) {
  const arabic = (await searchParams).lang === "ar";
  const t = homeTranslations[arabic ? "ar" : "fr"];
  const searchHref = arabic ? "/recherche?lang=ar" : "/recherche";
  const incomingHref = arabic ? "/registre?lang=ar" : "/registre";
  const outgoingHref = arabic ? "/sortant?lang=ar" : "/sortant";
  const basketsHref = arabic ? "/bannettes?lang=ar" : "/bannettes";
  const archivesHref = arabic ? "/archives?lang=ar" : "/archives";
  const notificationsHref = arabic ? "/notifications?lang=ar" : "/notifications";
  const contactsHref = arabic ? "/contacts?lang=ar" : "/contacts";
  const reportsHref = arabic ? "/rapports?lang=ar" : "/rapports";
  const profileHref = arabic ? "/profil?lang=ar" : "/profil";
  const administrationHref = arabic ? "/administration?lang=ar" : "/administration";
  const token = await getAccessToken();
  const userResult = await getCurrentUser(token);
  if (userResult.state !== "ready") redirect(arabic ? "/connexion?lang=ar" : "/connexion");
  const { access, roles, display_name: displayName } = userResult.data;
  const canRegisterIncoming = roles.includes("MAIL_OFFICE");
  const canRoute = roles.includes("ROUTING_AUTHORITY");
  const canTreat = access.tasks && roles.some((role) => ["UNIT_MANAGER", "CASE_OFFICER"].includes(role));
  const canSign = roles.includes("SIGNATORY");
  const canAdminister = access.organization || access.identities || access.audit;
  const canReport = roles.some((role) => ["MAIL_OFFICE", "ROUTING_AUTHORITY", "FUNCTIONAL_ADMIN", "AUDITOR", "UNIT_MANAGER", "CASE_OFFICER"].includes(role));
  const [dashboardResult, notificationsResult, unreadResult] = await Promise.all([
    access.incoming || access.outgoing ? getDashboard(token) : undefined,
    getNotifications(token, false, 0, 3),
    getUnreadCount(token),
  ]);
  const dashboard = dashboardResult?.state === "ready" ? dashboardResult.data : null;
  const unreadNotifications = unreadResult.state === "ready" ? unreadResult.data : "—";
  const today = new Intl.DateTimeFormat(arabic ? "ar" : "fr-FR", { dateStyle: "full", timeZone: "UTC" }).format(new Date());
  const initials = displayName.split(/\s+/).map((part) => part[0]).join("").slice(0, 2).toUpperCase();
  const closed = (dashboard?.closed_with_reply ?? 0) + (dashboard?.closed_without_reply ?? 0);
  const canInitiateOutgoing = userResult.data.can_create_outgoing;
  return (
    <>
      <a className="skip-link" href="#contenu" lang={arabic ? "ar" : "fr"}>{t.skip}</a>
      <div className="shell" lang={arabic ? "ar" : "fr"} dir={arabic ? "rtl" : "ltr"}>
        <aside className="sidebar" aria-label={t.navigation}>
          <div className="brand">
            <Link className="brand-identity" href={arabic ? "/?lang=ar" : "/"} aria-label="MCB — SYSGEC">
              <Image src="/MCB_logo.png" alt="MCB — Building The Digital Future" width={290} height={97} priority />
            </Link>
            <div className="brand-product">
              <strong>SYSGEC</strong>
              <span>{t.product}</span>
            </div>
          </div>
          <nav>
            <a className="nav-item active" href="#contenu" aria-current="page">{t.dashboard}</a>
            {access.incoming && <Link className="nav-item" href={incomingHref}>{t.incoming}</Link>}
            {access.tasks && <Link className="nav-item" href={basketsHref}>{t.tasks}</Link>}
            {access.outgoing && <Link className="nav-item" href={outgoingHref}>{t.outgoing}</Link>}
            {access.archives && <Link className="nav-item" href={archivesHref}>{t.archives}</Link>}
            {access.search && <Link className="nav-item" href={searchHref}>{t.search}</Link>}
            {(userResult.data.can_create_outgoing || roles.includes("FUNCTIONAL_ADMIN")) && <Link className="nav-item" href={contactsHref}>{t.contacts}</Link>}
            {canReport && <Link className="nav-item" href={reportsHref}>{t.reports}</Link>}
            <Link className="nav-item" href={notificationsHref}>{t.notifications} <span className="nav-count">{unreadNotifications}</span></Link>
            {canAdminister && <Link className="nav-item" href={administrationHref}>{t.administration}</Link>}
          </nav>
          <div className="sidebar-footer">
            <span className="status-dot" aria-hidden="true" /> {t.services}
            <small>{t.sync}</small>
          </div>
        </aside>

        <main id="contenu" className="main-content">
          <header className="topbar">
            <div>
              <p className="eyebrow">{today}</p>
              <h1>{t.greeting}{arabic ? "،" : ","} {displayName}</h1>
            </div>
            <div className="top-actions">
              <Link className="secondary-button language-switch" href={arabic ? "/" : "/?lang=ar"} hrefLang={arabic ? "fr" : "ar"}>{t.language}</Link>
              {access.search && <Link className="top-search-link" href={searchHref}>{t.searchMail}</Link>}
              <Link className="profile" href={profileHref} aria-label={t.profile}>
                <span className="avatar">{initials}</span>
                <span className="profile-name">{displayName}</span>
                <span aria-hidden="true">⌄</span>
              </Link>
              <a className="logout-button" href="/api/auth/logout">{t.logout}</a>
            </div>
          </header>

          {arabic && <p className="language-preview" role="status">{t.preview}</p>}
          {(access.incoming || access.outgoing || access.archives) && <section className="welcome-panel" aria-labelledby="welcome-title">
            <div>
              <p className="eyebrow warm">{t.overview}</p>
              <h2 id="welcome-title">{t.tracking}</h2>
            </div>
            <div className="welcome-actions">
              {canRegisterIncoming && <Link className="primary-button" href={arabic ? "/registre/nouveau?lang=ar" : "/registre/nouveau"}>{t.createIncoming}</Link>}
              {access.incoming && <Link className={canRegisterIncoming ? "secondary-button light" : "primary-button"} href={incomingHref}>{t.incoming}</Link>}
              {access.outgoing && <Link className="secondary-button light" href={outgoingHref}>{t.outgoing}</Link>}
              {canInitiateOutgoing && <Link className="secondary-button light" href={arabic ? "/sortant/nouveau?lang=ar" : "/sortant/nouveau"}>{t.createOutgoing}</Link>}
              {access.archives && <Link className="secondary-button light" href={archivesHref}>{t.archives}</Link>}
            </div>
          </section>}

          {dashboard && (canRoute || canTreat || access.outgoing) && <section className="metrics" aria-label={t.indicators}>
            {canRoute && <article className="metric-card"><span>{t.toRoute}</span><strong>{dashboard.to_route}</strong><small>{t.inScope}</small></article>}
            {canTreat && <article className="metric-card"><span>{t.processing}</span><strong>{dashboard.in_progress}</strong><small>{t.inScope}</small></article>}
            {canTreat && <article className="metric-card alert"><span>{t.overdue}</span><strong>{dashboard.overdue}</strong><small className="negative">{t.priority}</small></article>}
            {access.outgoing && <Link className="metric-card metric-card-link" href={outgoingHref}><span>{t.dispatched}</span><strong>{dashboard.sent}</strong><small>{dashboard.to_dispatch} {t.toDispatch}</small></Link>}
          </section>}

          {(access.tasks || (dashboard && access.incoming)) && <div className="content-grid">
            {access.tasks && <section className="panel activity-panel" id="bannettes" aria-labelledby="activity-title">
              <div className="panel-heading">
                <div><p className="eyebrow">{t.now}</p><h2 id="activity-title">{t.myPriorities}</h2></div>
                <Link href={basketsHref}>{t.seeAll}</Link>
              </div>
              <div className="priority-list">
                <Link className="priority-row" href={basketsHref}><span className="priority-mark urgent" /><span><strong>{t.openTasks}</strong><small>{t.tasksIntro}</small></span><time>{t.see}</time></Link>
              </div>
            </section>}

            {dashboard && access.incoming && <section className="panel flow-panel" id="registre" aria-labelledby="flow-title">
              <div className="panel-heading"><div><p className="eyebrow">{t.registerActivity}</p><h2 id="flow-title">{t.mailFlow}</h2></div><span className="period">{t.allPeriods}</span></div>
              <div className="flow-visual" aria-label={t.processingIndicators}>
                <div className="flow-ring"><strong>{dashboard?.received ?? "—"}</strong><span>{t.received}</span></div>
                <div className="legend"><span><i className="legend-dot blue" />{t.reception} <b>{dashboard?.received ?? "—"}</b></span><span><i className="legend-dot teal" />{t.treatment} <b>{dashboard?.in_progress ?? "—"}</b></span><span><i className="legend-dot copper" />{t.approval} <b>{dashboard?.to_approve ?? "—"}</b></span><span><i className="legend-dot pale" />{t.closure} <b>{closed}</b></span></div>
              </div>
            </section>}
          </div>}

          <section className="panel notice-panel" id="notifications" aria-labelledby="notice-title">
            <div className="panel-heading"><div><p className="eyebrow">{t.recentNotifications}</p><h2 id="notice-title">{t.latestNotifications}</h2></div><Link href={notificationsHref}>{t.showAll}</Link></div>
            <div className="notice-list">
              {notificationsResult.state !== "ready" ? <p>{t.unavailableNotifications}</p>
                : notificationsResult.data.length === 0 ? <p>{t.noNotifications}</p>
                : notificationsResult.data.map((item) => {
                  const content = notificationContent(item, arabic ? "ar" : "fr");
                  return (
                  <p key={item.id}>
                    <span className="notice-icon" aria-hidden="true">{item.read_at ? "✓" : "•"}</span>
                    <span><strong lang={content.language} dir={content.language === "ar" ? "rtl" : "ltr"}>{content.title}</strong>{!item.read_at && <> · <strong>{t.unread}</strong></>}<small lang={content.language} dir={content.language === "ar" ? "rtl" : "ltr"}>{content.message}</small></span>
                  </p>
                ); })}
              {canSign && dashboard && <p><span className="notice-icon copper-icon">!</span><span><strong>{dashboard.to_sign} {t.pendingSignature}</strong><small>{t.calculatedScope}</small></span></p>}
            </div>
          </section>
        </main>
      </div>
    </>
  );
}
