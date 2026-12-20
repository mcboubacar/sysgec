import Link from "next/link";
import { PortalPage } from "../../../components/portal-page";

export default function EntitiesPage() {
  return <PortalPage eyebrow="Organisation" title="Entités et périmètres" intro="Gérez les unités responsables et leurs rattachements.">
    <section className="panel admin-detail"><h2>Unités administratives</h2><p>Cette page accueillera la création, la modification et la consultation des unités de travail.</p><span className="coming-soon">Disponible avec le rôle administrateur</span><Link className="back-link" href="/administration">← Retour à l’administration</Link></section>
  </PortalPage>;
}
