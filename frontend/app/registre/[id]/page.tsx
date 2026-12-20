import Link from "next/link";
import { getCorrespondence, getCurrentUser, getUnits } from "../../../lib/api";
import { WorkflowForm, WorkflowNotice } from "../../../components/workflow-form";
import { getAccessToken } from "../../../lib/session";

export default async function CorrespondencePage({ params, searchParams }: { params: Promise<{ id: string }>; searchParams: Promise<{error?:string;ok?:string}> }) {
  const { id } = await params;
  const token = await getAccessToken();
  const [result, me, units] = await Promise.all([getCorrespondence(id,token),getCurrentUser(token),getUnits(token)]);
  const user = me.data;
  const item = result.data;
  const route = user?.roles.includes("ROUTING_AUTHORITY");
  const treat = user?.roles.some(r => ["CASE_OFFICER","UNIT_MANAGER"].includes(r)) && item?.responsible_unit_id === user?.organizational_unit_id;
  const props = {id,version:item?.row_version ?? 1};
  return <main className="registry-page">
    <Link className="back-link" href="/registre">← Courrier entrant</Link>
    {result.state === "unauthenticated" ? <section className="empty-state"><h2>Connectez-vous pour voir ce courrier</h2><p>Les détails sont réservés aux utilisateurs autorisés.</p><a className="secondary-button" href="/api/auth/login">Se connecter</a></section> : result.state === "error" ? <section className="empty-state"><h2>Courrier introuvable</h2><p>{result.message}</p></section> : <>
      <div className="registry-header"><div><p className="eyebrow">Fiche du courrier</p><h1>{result.data!.reference}</h1><p className="page-intro">{result.data!.subject}</p></div><span className={`priority-pill ${result.data!.priority.toLowerCase()}`}>{result.data!.priority}</span></div>
      <section className="detail-grid"><article className="panel"><p className="eyebrow">Informations</p><dl><dt>Objet</dt><dd>{result.data!.subject}</dd><dt>État</dt><dd>{result.data!.status}</dd><dt>Réception</dt><dd>{new Date(result.data!.received_at).toLocaleString("fr-FR")}</dd><dt>Confidentialité</dt><dd>{result.data!.confidentiality}</dd></dl></article><article className="panel"><p className="eyebrow">Résumé</p><p className="detail-copy">{result.data!.summary ?? "Aucun résumé n’a été ajouté."}</p><p className="eyebrow">Unité responsable</p><p className="detail-copy">{result.data!.responsible_unit_id ?? "Pas encore affecté"}</p></article></section>
      {item?.linked_reply_numbers?.length ? (
        <section className="panel" aria-label="Réponses rattachées">
          <h2>Réponses rattachées</h2>
          <ul>
            {item.linked_reply_numbers.map(number => <li key={number}>{number}</li>)}
          </ul>
        </section>
      ) : null}
      <WorkflowNotice {...await searchParams}/>
      {item?.archive_status === "ARCHIVED" && <Link href="/archives">Consulter les archives</Link>}
      {user?.roles.some(role => ["MAIL_OFFICE", "ROUTING_AUTHORITY"].includes(role))
        && item && ["CLOSED_WITH_REPLY", "CLOSED_WITHOUT_REPLY", "CLOSED"].includes(item.status)
        && item.archive_status !== "ARCHIVED" && (
        <WorkflowForm {...props} command="archive" label="Archiver le courrier">
          <label>Règle de conservation<input name="retention_rule" required maxLength={200} /></label>
        </WorkflowForm>
      )}
      {treat && item?.status === "PENDING_REPLY" && (
        <WorkflowForm {...props} command="attach-reply" label="Rattacher la réponse">
          <label>
            Numéro officiel de la réponse
            <input name="official_number" required maxLength={100} />
          </label>
        </WorkflowForm>
      )}
      {route && item?.status === "REGISTERED" && <WorkflowForm {...props} command="submit-routing" label="Transmettre à la ventilation"/>}
      {route && item?.status === "PENDING_ROUTING" && <WorkflowForm {...props} command="assign" label="Ventiler le courrier">
        <label>Structure destinataire<select required name="organizational_unit_id" defaultValue=""><option value="">Choisir une structure</option>{units.data?.filter(u=>u.parent_id===user?.organizational_unit_id).map(u=><option key={u.id} value={u.id}>{u.name}</option>)}</select></label>
        <label>Objet de la transmission<select name="purpose"><option value="ACTION">Pour suite à donner</option><option value="INFORMATION">Pour information</option></select></label>
      </WorkflowForm>}
      {treat && item?.status === "PENDING_REPLY" && !!item.linked_reply_numbers?.length && (
        <WorkflowForm {...props} command="close-with-reply" label="Clôturer avec réponse">
          <label>
            Réponse expédiée
            <select name="official_number" required defaultValue="">
              <option value="">Choisir la réponse</option>
              {item.linked_reply_numbers.map(number => <option key={number}>{number}</option>)}
            </select>
          </label>
        </WorkflowForm>
      )}
      {treat && item?.status === "ASSIGNED" && <WorkflowForm {...props} command="start" label="Prendre en charge"/>}
      {treat && item?.status === "IN_PROGRESS" && <><WorkflowForm {...props} command="prepare-reply" label="Préparer une réponse"/><WorkflowForm {...props} command="close-without-reply" label="Classer sans réponse"><label>Motif<textarea name="reason" required/></label></WorkflowForm></>}
    </>}
  </main>;
}
