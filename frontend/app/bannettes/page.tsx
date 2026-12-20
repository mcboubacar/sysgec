import { getIncoming } from "../../lib/api";
import { getAccessToken } from "../../lib/session";
import { AccessState, PortalPage } from "../../components/portal-page";

export default async function BasketsPage() {
  const result = await getIncoming(await getAccessToken());
  return <PortalPage eyebrow="Travail quotidien" title="Mes courriers à traiter" intro="Les courriers qui attendent une action dans votre périmètre.">
    {result.state === "unauthenticated" ? <AccessState title="Connectez-vous pour ouvrir vos bannettes" message="Les affectations et échéances sont filtrées par votre session." /> : result.state === "error" ? <section className="empty-state"><h2>Les bannettes sont indisponibles</h2><p>{result.message}</p></section> : <section className="registry-table"><div className="table-toolbar"><h2>{result.items.length} éléments à traiter</h2></div><div className="table-scroll"><table><thead><tr><th>Référence</th><th>Objet</th><th>État</th><th>Priorité</th></tr></thead><tbody>{result.items.map((item) => <tr key={item.id}><td><strong>{item.reference}</strong></td><td>{item.subject}</td><td>{item.status}</td><td><span className={`priority-pill ${item.priority.toLowerCase()}`}>{item.priority}</span></td></tr>)}</tbody></table></div></section>}
  </PortalPage>;
}
