import Link from "next/link";
import { redirect } from "next/navigation";
import { getAccessToken } from "../../../lib/session";

async function registerIncoming(formData: FormData) {
  "use server";

  const token = await getAccessToken();
  if (!token) redirect("/api/auth/login?returnTo=/registre/nouveau");

  const receivedAt = String(formData.get("received_at") ?? "");
  const payload = {
    subject: String(formData.get("subject") ?? ""),
    summary: String(formData.get("summary") ?? "") || null,
    external_reference: String(formData.get("external_reference") ?? "") || null,
    channel: String(formData.get("channel") ?? "") || null,
    received_at: new Date(receivedAt).toISOString(),
    priority: String(formData.get("priority") ?? "NORMAL"),
    confidentiality: String(formData.get("confidentiality") ?? "NORMAL"),
    sender: {
      name: String(formData.get("sender_name") ?? ""),
      organization: String(formData.get("sender_organization") ?? "") || null,
      email: String(formData.get("sender_email") ?? "") || null,
      phone: null,
    },
    recipients: [],
  };

  const response = await fetch(`${process.env.SYSGEC_INTERNAL_API_URL ?? "http://localhost:8000"}/api/v1/incoming`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    cache: "no-store",
  });

  if (response.ok) redirect("/registre?created=1");
  redirect("/registre/nouveau?error=registration");
}

export default async function NewIncomingPage({ searchParams }: { searchParams: Promise<{ error?: string }> }) {
  const { error } = await searchParams;
  return <main className="registry-page">
    <Link className="back-link" href="/registre">← Courrier entrant</Link>
    <div className="registry-header"><div><p className="eyebrow">Courrier arrivé</p><h1>Enregistrer un courrier</h1><p className="page-intro">Saisissez les informations essentielles du courrier reçu.</p></div></div>
    {error && <p className="form-error" role="alert">Le courrier n’a pas pu être enregistré. Vérifiez les champs puis réessayez.</p>}
    <form className="entry-form panel" action={registerIncoming}>
      <div className="form-grid">
        <label>Objet<input name="subject" required maxLength={500} /></label>
        <label>Référence externe<input name="external_reference" maxLength={200} /></label>
        <label>Date de réception<input name="received_at" type="datetime-local" required /></label>
        <label>Canal<select name="channel" defaultValue="COURRIER"><option>COURRIER</option><option>EMAIL</option><option>DEPOT</option><option>AUTRE</option></select></label>
        <label>Priorité<select name="priority" defaultValue="NORMAL"><option value="LOW">Faible</option><option value="NORMAL">Normale</option><option value="HIGH">Haute</option><option value="URGENT">Urgente</option></select></label>
        <label>Confidentialité<select name="confidentiality" defaultValue="NORMAL"><option value="NORMAL">Normale</option><option value="SENSITIVE">Sensible</option><option value="RESTRICTED">Restreinte</option><option value="SECRET">Secrète</option></select></label>
        <label>Expéditeur<input name="sender_name" required maxLength={300} /></label>
        <label>Organisation de l’expéditeur<input name="sender_organization" maxLength={300} /></label>
      </div>
      <label>Résumé<textarea name="summary" rows={5} maxLength={10000} /></label>
      <div className="form-actions"><Link className="secondary-button" href="/registre">Annuler</Link><button className="primary-button dark" type="submit">Enregistrer le courrier</button></div>
    </form>
  </main>;
}
