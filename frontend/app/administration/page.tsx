import { PortalPage } from "../../components/portal-page";
import Link from "next/link";

export default function AdministrationPage() {
  return <PortalPage eyebrow="Gouvernance" title="Administration" intro="Les réglages fonctionnels de votre organisation.">
    <section className="admin-grid">
      <Link className="panel admin-card" href="/administration/entites"><p className="eyebrow">Organisation</p><h2>Entités et périmètres</h2><p>Gérez les unités responsables et leurs rattachements.</p><span className="coming-soon">Disponible avec le rôle administrateur</span></Link>
      <Link className="panel admin-card" href="/administration/utilisateurs"><p className="eyebrow">Comptes</p><h2>Utilisateurs et rôles</h2><p>Créez les identités dans Keycloak et attribuez les rôles métier SYSGEC.</p><span className="coming-soon">Gestionnaire d’identité institutionnel</span></Link>
      <Link className="panel admin-card" href="/administration/habilitations"><p className="eyebrow">Habilitations</p><h2>Rôles et accès</h2><p>Consultez les rôles fonctionnels utilisés par l’application.</p><span className="coming-soon">Accès réservé à l’administration</span></Link>
      <Link className="panel admin-card" href="/administration/audit"><p className="eyebrow">Traçabilité</p><h2>Journal d’audit</h2><p>Consultez les événements sensibles et les exports réalisés.</p><span className="coming-soon">Lecture réservée aux auditeurs</span></Link>
    </section>
  </PortalPage>;
}
