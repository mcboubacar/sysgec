import { getCurrentUser, getOutgoing } from "../../lib/api";
import { getAccessToken } from "../../lib/session";
import { AccessState, PortalPage } from "../../components/portal-page";
import Link from "next/link";
import { WorkflowForm, WorkflowNotice } from "../../components/workflow-form";

export default async function OutgoingPage({searchParams}: {searchParams: Promise<{ok?:string;error?:string}>}) {
  const token = await getAccessToken();
  const [result, userResult] = await Promise.all([getOutgoing(token), getCurrentUser(token)]);
  const canInitiate = userResult.state === "ready" && userResult.data.roles.some((role) => ["MAIL_OFFICE", "UNIT_MANAGER", "CASE_OFFICER"].includes(role));
  return <PortalPage eyebrow="Courrier sortant" title="Courrier sortant" intro="Suivez les courriers préparés, validés et envoyés par l’administration.">
    {canInitiate && <Link className="primary-button dark" href="/sortant/nouveau">Initier un courrier</Link>}
    <WorkflowNotice {...await searchParams}/>
    {result.state === "unauthenticated" ? <AccessState title="Connectez-vous pour ouvrir le courrier sortant" message="Le courrier sortant applique les droits de votre session." /> : result.state === "error" ? <section className="empty-state"><h2>Le courrier sortant est indisponible</h2><p>{result.message}</p></section> : (result.data ?? []).length === 0 ? <section className="empty-state"><span className="empty-icon" aria-hidden="true">✓</span><h2>Aucun courrier sortant</h2><p>Les nouveaux courriers apparaîtront ici.</p></section> : <section className="registry-table"><div className="table-toolbar"><h2>{(result.data ?? []).length} courriers sortants</h2></div><div className="table-scroll"><table><thead><tr><th>Référence</th><th>Objet</th><th>État</th><th>Numéro officiel</th></tr></thead><tbody>{(result.data ?? []).map((item) => <tr key={item.id}><td><strong>{item.reference}</strong><details><summary>Ouvrir le dossier</summary>
      <p>{item.content_text}</p>
      {canInitiate && ["DRAFT","RETURNED"].includes(item.status) && <>
        <WorkflowForm outgoing id={item.id} version={item.row_version} command="versions" label="Enregistrer les modifications"><label>Texte du projet<textarea name="content_text" required defaultValue={item.content_text ?? ""}/></label></WorkflowForm>
        <WorkflowForm outgoing id={item.id} version={item.row_version} command="submit" label="Soumettre pour approbation"/></>}
      {userResult.data?.roles.includes("APPROVER") && item.status==="PENDING_APPROVAL" && <><WorkflowForm outgoing id={item.id} version={item.row_version} command="approve" label="Approuver le projet"/><WorkflowForm outgoing id={item.id} version={item.row_version} command="reject" label="Demander une correction"><label>Motif<textarea name="comment" required/></label></WorkflowForm></>}
      {userResult.data?.roles.includes("APPROVER") && item.status==="APPROVED" && <WorkflowForm outgoing id={item.id} version={item.row_version} command="request-signature" label="Transmettre au signataire"/>}
      {userResult.data?.roles.includes("SIGNATORY") && item.status==="PENDING_SIGNATURE" && <WorkflowForm outgoing id={item.id} version={item.row_version} command="sign" label="Déposer la version signée"><label>Document signé (PDF)<input type="file" name="file" accept="application/pdf" required/></label></WorkflowForm>}
      {userResult.data?.roles.includes("MAIL_OFFICE") && item.status==="SIGNED" && <WorkflowForm outgoing id={item.id} version={item.row_version} command="register" label="Valider et attribuer le numéro officiel"/>}
      {userResult.data?.roles.includes("MAIL_OFFICE") && item.status === "REGISTERED" && (
        <WorkflowForm outgoing id={item.id} version={item.row_version} command="dispatch" label="Consigner l’expédition">
          <label>
            Référence du justificatif d’expédition
            <input name="proof_reference" required maxLength={500} />
          </label>
        </WorkflowForm>
      )}
      {userResult.data?.roles.includes("MAIL_OFFICE") && item.status === "DISPATCHED" && (
        <WorkflowForm outgoing id={item.id} version={item.row_version} command="close" label="Clôturer le courrier" />
      )}
      {userResult.data?.roles.some(role => ["MAIL_OFFICE", "ROUTING_AUTHORITY"].includes(role))
        && item.status === "CLOSED" && item.archive_status !== "ARCHIVED" && (
        <WorkflowForm outgoing id={item.id} version={item.row_version} command="archive" label="Archiver le courrier">
          <label>Règle de conservation<input name="retention_rule" required maxLength={200} /></label>
        </WorkflowForm>
      )}
    </details></td><td>{item.subject}<small>{item.summary ?? "Sans résumé"}</small></td><td>{item.status}</td><td>{item.official_number ?? "Non attribué"}</td></tr>)}</tbody></table></div></section>}
  </PortalPage>;
}
