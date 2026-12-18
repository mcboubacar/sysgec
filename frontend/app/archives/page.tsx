import { getArchive } from "../../lib/api";
import { getAccessToken } from "../../lib/session";
import { AccessState, PortalPage } from "../../components/portal-page";

export default async function ArchivesPage() {
  const result = await getArchive(await getAccessToken());
  return <PortalPage eyebrow="Conservation" title="Archives" intro="Retrouvez les courriers clôturés et leurs règles de conservation.">
    {result.state === "unauthenticated" ? <AccessState title="Connectez-vous pour ouvrir les archives" message="L’accès est limité aux habilitations d’archives." /> : result.state === "error" ? <section className="empty-state"><h2>Les archives sont indisponibles</h2><p>{result.message}</p></section> : (result.data ?? []).length === 0 ? <section className="empty-state"><span className="empty-icon" aria-hidden="true">✓</span><h2>Aucune archive</h2><p>Les dossiers clôturés apparaîtront ici.</p></section> : <section className="registry-table"><div className="table-toolbar"><h2>{(result.data ?? []).length} dossiers archivés</h2></div><div className="table-scroll"><table><thead><tr><th>Courrier</th><th>Archivé le</th><th>Conservation</th><th>Emplacement</th></tr></thead><tbody>{(result.data ?? []).map((item) => <tr key={item.correspondence_id}><td><strong>{item.correspondence_id.slice(0, 8)}</strong></td><td>{new Date(item.archived_at).toLocaleDateString("fr-FR")}</td><td>{item.retention_rule}</td><td>{item.physical_location ?? "Numérique"}</td></tr>)}</tbody></table></div></section>}
  </PortalPage>;
}
