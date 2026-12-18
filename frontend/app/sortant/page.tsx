import { getCurrentUser, getOutgoing } from "../../lib/api";
import { getAccessToken } from "../../lib/session";
import { AccessState, PortalPage } from "../../components/portal-page";
import Link from "next/link";

export default async function OutgoingPage() {
  const token = await getAccessToken();
  const [result, userResult] = await Promise.all([getOutgoing(token), getCurrentUser(token)]);
  const canInitiate = userResult.state === "ready" && userResult.data.roles.some((role) => ["MAIL_OFFICE", "UNIT_MANAGER", "CASE_OFFICER"].includes(role));
  return <PortalPage eyebrow="Courrier sortant" title="Courrier sortant" intro="Suivez les courriers préparés, validés et envoyés par l’administration.">
    {canInitiate && <Link className="primary-button dark" href="/sortant/nouveau">Initier un courrier</Link>}
    {result.state === "unauthenticated" ? <AccessState title="Connectez-vous pour ouvrir le courrier sortant" message="Le courrier sortant applique les droits de votre session." /> : result.state === "error" ? <section className="empty-state"><h2>Le courrier sortant est indisponible</h2><p>{result.message}</p></section> : (result.data ?? []).length === 0 ? <section className="empty-state"><span className="empty-icon" aria-hidden="true">✓</span><h2>Aucun courrier sortant</h2><p>Les nouveaux courriers apparaîtront ici.</p></section> : <section className="registry-table"><div className="table-toolbar"><h2>{(result.data ?? []).length} courriers sortants</h2></div><div className="table-scroll"><table><thead><tr><th>Référence</th><th>Objet</th><th>État</th><th>Numéro officiel</th></tr></thead><tbody>{(result.data ?? []).map((item) => <tr key={item.id}><td><strong>{item.reference}</strong></td><td>{item.subject}<small>{item.summary ?? "Sans résumé"}</small></td><td>{item.status}</td><td>{item.official_number ?? "Non attribué"}</td></tr>)}</tbody></table></div></section>}
  </PortalPage>;
}
