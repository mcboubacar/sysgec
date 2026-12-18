import Link from "next/link";
import { getCorrespondence } from "../../../lib/api";
import { getAccessToken } from "../../../lib/session";

export default async function CorrespondencePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const result = await getCorrespondence(id, await getAccessToken());
  return <main className="registry-page">
    <Link className="back-link" href="/registre">← Courrier entrant</Link>
    {result.state === "unauthenticated" ? <section className="empty-state"><h2>Connectez-vous pour voir ce courrier</h2><p>Les détails sont réservés aux utilisateurs autorisés.</p><a className="secondary-button" href="/api/auth/login">Se connecter</a></section> : result.state === "error" ? <section className="empty-state"><h2>Courrier introuvable</h2><p>{result.message}</p></section> : <>
      <div className="registry-header"><div><p className="eyebrow">Fiche du courrier</p><h1>{result.data!.reference}</h1><p className="page-intro">{result.data!.subject}</p></div><span className={`priority-pill ${result.data!.priority.toLowerCase()}`}>{result.data!.priority}</span></div>
      <section className="detail-grid"><article className="panel"><p className="eyebrow">Informations</p><dl><dt>Objet</dt><dd>{result.data!.subject}</dd><dt>État</dt><dd>{result.data!.status}</dd><dt>Réception</dt><dd>{new Date(result.data!.received_at).toLocaleString("fr-FR")}</dd><dt>Confidentialité</dt><dd>{result.data!.confidentiality}</dd></dl></article><article className="panel"><p className="eyebrow">Résumé</p><p className="detail-copy">{result.data!.summary ?? "Aucun résumé n’a été ajouté."}</p><p className="eyebrow">Unité responsable</p><p className="detail-copy">{result.data!.responsible_unit_id ?? "Pas encore affecté"}</p></article></section>
    </>}
  </main>;
}
