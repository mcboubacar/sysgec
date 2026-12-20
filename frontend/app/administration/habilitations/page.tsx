import Link from "next/link";
import { PortalPage } from "../../../components/portal-page";

export default function PermissionsPage() {
  return <PortalPage eyebrow="Habilitations" title="Rôles et accès" intro="Contrôlez les droits métier associés aux utilisateurs.">
    <section className="panel admin-detail"><h2>Rôles applicatifs</h2><p>Les habilitations fonctionnelles sont gérées ici, tandis que l’identité reste administrée dans Keycloak.</p><span className="coming-soon">Configuration Keycloak requise</span><Link className="back-link" href="/administration">← Retour à l’administration</Link></section>
  </PortalPage>;
}
