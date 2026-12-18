import Link from "next/link";
import { PortalPage } from "../../../components/portal-page";

export default function AuditPage() {
  return <PortalPage eyebrow="Traçabilité" title="Journal d’audit" intro="Consultez les événements sensibles et les exports réalisés.">
    <section className="panel admin-detail"><h2>Événements enregistrés</h2><p>Les actions importantes seront consultables avec leur date, leur auteur et leur objet.</p><span className="coming-soon">Lecture réservée aux auditeurs</span><Link className="back-link" href="/administration">← Retour à l’administration</Link></section>
  </PortalPage>;
}
