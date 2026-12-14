export default function Home() {
  return (
    <>
      <a className="skip-link" href="#contenu">Aller au contenu</a>
      <div className="shell">
        <aside className="sidebar" aria-label="Navigation principale">
          <div className="brand">
            <span className="brand-mark" aria-hidden="true">S</span>
            <div>
              <strong>SYSGEC</strong>
              <span>Courrier administratif</span>
            </div>
          </div>
          <nav>
            <a className="nav-item active" href="#tableau-de-bord" aria-current="page">Tableau de bord</a>
            <a className="nav-item" href="#registre">Registre entrant</a>
            <a className="nav-item" href="#bannettes">Mes bannettes</a>
            <a className="nav-item" href="#archives">Archives</a>
            <a className="nav-item" href="#notifications">Notifications <span className="nav-count">4</span></a>
            <a className="nav-item" href="#administration">Administration</a>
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
              <h1>Bonjour, Admin</h1>
            </div>
            <div className="top-actions">
              <button className="icon-button" type="button" aria-label="Rechercher">⌕</button>
              <button className="profile" type="button" aria-label="Ouvrir le profil administrateur">
                <span className="avatar">AD</span>
                <span className="profile-name">Administrateur</span>
                <span aria-hidden="true">⌄</span>
              </button>
            </div>
          </header>

          <section className="welcome-panel" aria-labelledby="welcome-title">
            <div>
              <p className="eyebrow warm">Vue d’ensemble</p>
              <h2 id="welcome-title">Le courrier avance.</h2>
              <p>Retrouvez les dossiers à traiter et les échéances qui appellent votre attention.</p>
            </div>
            <a className="primary-button" href="#registre">Ouvrir le registre</a>
          </section>

          <section className="metrics" aria-label="Indicateurs du jour">
            <article className="metric-card"><span>À ventiler</span><strong>18</strong><small className="positive">+6 depuis hier</small></article>
            <article className="metric-card"><span>En traitement</span><strong>42</strong><small>11 dans mon périmètre</small></article>
            <article className="metric-card alert"><span>Échéances proches</span><strong>07</strong><small className="negative">3 en retard</small></article>
            <article className="metric-card"><span>Courriers départ</span><strong>12</strong><small>4 en attente de signature</small></article>
          </section>

          <div className="content-grid">
            <section className="panel activity-panel" id="bannettes" aria-labelledby="activity-title">
              <div className="panel-heading">
                <div><p className="eyebrow">À traiter maintenant</p><h2 id="activity-title">Mes priorités</h2></div>
                <a href="#registre">Voir tout</a>
              </div>
              <div className="priority-list">
                <a className="priority-row" href="#courrier-1"><span className="priority-mark urgent" /><span><strong>Réponse au ministère de la Fonction publique</strong><small>ARR-2026-00184 · Direction générale</small></span><time>Il y a 12 min</time></a>
                <a className="priority-row" href="#courrier-2"><span className="priority-mark today" /><span><strong>Demande de collaboration institutionnelle</strong><small>ARR-2026-00176 · Direction technique</small></span><time>Aujourd’hui</time></a>
                <a className="priority-row" href="#courrier-3"><span className="priority-mark normal" /><span><strong>Projet de protocole d’accord</strong><small>DEP-2026-00043 · En attente de signature</small></span><time>Demain</time></a>
              </div>
            </section>

            <section className="panel flow-panel" id="registre" aria-labelledby="flow-title">
              <div className="panel-heading"><div><p className="eyebrow">Activité récente</p><h2 id="flow-title">Le flux du courrier</h2></div><span className="period">Cette semaine ⌄</span></div>
              <div className="flow-visual" aria-label="Répartition des courriers par étape">
                <div className="flow-ring"><strong>86</strong><span>courriers</span></div>
                <div className="legend"><span><i className="legend-dot blue" />Réception <b>34</b></span><span><i className="legend-dot teal" />Traitement <b>29</b></span><span><i className="legend-dot copper" />Validation <b>15</b></span><span><i className="legend-dot pale" />Clôture <b>8</b></span></div>
              </div>
            </section>
          </div>

          <section className="panel notice-panel" id="notifications" aria-labelledby="notice-title">
            <div className="panel-heading"><div><p className="eyebrow">À ne pas manquer</p><h2 id="notice-title">Dernières notifications</h2></div><a href="#notifications">Tout afficher</a></div>
            <div className="notice-list"><p><span className="notice-icon">↗</span><span><strong>Courrier affecté à votre unité</strong><small>ARR-2026-00184 · il y a 12 minutes</small></span></p><p><span className="notice-icon copper-icon">!</span><span><strong>Échéance dans moins de 24 heures</strong><small>ARR-2026-00163 · il y a 1 heure</small></span></p></div>
          </section>
        </main>
      </div>
    </>
  );
}
