import Link from "next/link";
import { redirect } from "next/navigation";
import { getAccessToken } from "../../../lib/session";

async function initiateOutgoing(formData: FormData) {
  "use server";

  const token = await getAccessToken();
  if (!token) redirect("/api/auth/login?returnTo=/sortant/nouveau");

  const response = await fetch(`${process.env.SYSGEC_INTERNAL_API_URL ?? "http://localhost:8000"}/api/v1/outgoing`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
    body: JSON.stringify({
      subject: String(formData.get("subject") ?? ""),
      summary: String(formData.get("summary") ?? "") || null,
      letter_date: new Date(String(formData.get("letter_date") ?? "")).toISOString(),
      origin: "SPONTANEOUS",
      draft_text: String(formData.get("draft_text") ?? ""),
      recipients: [{
        name: String(formData.get("recipient_name") ?? ""),
        organization: String(formData.get("recipient_organization") ?? "") || null,
        email: String(formData.get("recipient_email") ?? "") || null,
        phone: null,
      }],
      copies: [],
      reply_to_ids: [],
    }),
    cache: "no-store",
  });

  if (response.ok) redirect("/sortant?created=1");
  redirect("/sortant/nouveau?error=creation");
}

export default async function NewOutgoingPage({ searchParams }: { searchParams: Promise<{ error?: string }> }) {
  const { error } = await searchParams;
  return <main className="registry-page">
    <Link className="back-link" href="/sortant">← Courrier sortant</Link>
    <div className="registry-header"><div><p className="eyebrow">Nouveau courrier</p><h1>Initier un courrier</h1><p className="page-intro">Créez un projet de courrier sortant pour le soumettre au circuit de validation.</p></div></div>
    {error && <p className="form-error" role="alert">Le courrier n’a pas pu être créé. Vérifiez les champs puis réessayez.</p>}
    <form className="entry-form panel" action={initiateOutgoing}>
      <div className="form-grid">
        <label>Objet<input name="subject" required maxLength={500} /></label>
        <label>Date du courrier<input name="letter_date" type="datetime-local" required /></label>
        <label>Destinataire<input name="recipient_name" required maxLength={300} /></label>
        <label>Organisation<input name="recipient_organization" maxLength={300} /></label>
        <label>Adresse électronique<input name="recipient_email" type="email" maxLength={320} /></label>
      </div>
      <label>Résumé<textarea name="summary" rows={3} maxLength={10000} /></label>
      <label>Projet de courrier<textarea name="draft_text" rows={10} required maxLength={100000} /></label>
      <div className="form-actions"><Link className="secondary-button" href="/sortant">Annuler</Link><button className="primary-button dark" type="submit">Créer le projet</button></div>
    </form>
  </main>;
}
