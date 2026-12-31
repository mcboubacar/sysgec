import Link from "next/link";
import { redirect } from "next/navigation";
import { getCorrespondence, getCurrentUser, getDirectoryContact } from "../../../lib/api";
import { AccessState } from "../../../components/portal-page";
import { getAccessToken } from "../../../lib/session";
import { incomingFormTranslations } from "../../../lib/form-translations";
import { withUiLocale } from "../../../lib/locale-url";

async function registerIncoming(formData: FormData) {
  "use server";

  const locale = formData.get("lang") === "ar" ? "ar" : "fr";
  const followUpId = String(formData.get("follow_up_to_id") ?? "").trim();
  const token = await getAccessToken();
  if (!token) redirect("/api/auth/login?returnTo=" + encodeURIComponent(withUiLocale(followUpId ? `/registre/nouveau?suivi_de=${encodeURIComponent(followUpId)}` : "/registre/nouveau", locale)));

  const returnPath = withUiLocale(followUpId ? `/registre/nouveau?suivi_de=${encodeURIComponent(followUpId)}` : "/registre/nouveau", locale);
  const receivedAt = String(formData.get("received_at") ?? "");
  const receivedDate = new Date(receivedAt);
  if (Number.isNaN(receivedDate.getTime())) redirect(`${returnPath}${returnPath.includes("?") ? "&" : "?"}error=registration`);
  const payload = {
    subject: String(formData.get("subject") ?? ""),
    summary: String(formData.get("summary") ?? "") || null,
    external_reference: String(formData.get("external_reference") ?? "") || null,
    channel: String(formData.get("channel") ?? "") || null,
    received_at: receivedDate.toISOString(),
    priority: String(formData.get("priority") ?? "NORMAL"),
    confidentiality: String(formData.get("confidentiality") ?? "NORMAL"),
    follow_up_to_id: followUpId || null,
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
  }).catch(() => null);

  if (response?.ok) {
    if (followUpId) {
      const created = await response.json().catch(() => null) as { id?: string } | null;
      if (created?.id) redirect(withUiLocale(`/registre/${encodeURIComponent(created.id)}?ok=suivi`, locale));
    }
    redirect(withUiLocale("/registre?created=1", locale));
  }
  const error = response?.status === 403 ? "habilitation" : followUpId && [404, 409, 422].includes(response?.status ?? 0) ? "suivi" : "registration";
  redirect(`${returnPath}${returnPath.includes("?") ? "&" : "?"}error=${error}`);
}

export default async function NewIncomingPage({ searchParams }: { searchParams: Promise<{ error?: string; contact?: string; suivi_de?: string; lang?: string }> }) {
  const { error, contact: contactId, suivi_de: followUpId, lang } = await searchParams;
  const locale = lang === "ar" ? "ar" : "fr";
  const t = incomingFormTranslations[locale];
  const newPath = withUiLocale(followUpId ? `/registre/nouveau?suivi_de=${encodeURIComponent(followUpId)}` : contactId ? `/registre/nouveau?contact=${encodeURIComponent(contactId)}` : "/registre/nouveau", locale);
  const homePath = withUiLocale("/", locale);
  const registerPath = withUiLocale("/registre", locale);
  const token = await getAccessToken();
  const user = await getCurrentUser(token);
  if (user.state === "unauthenticated" && user.status !== 403) {
    return <main className="registry-page" lang={locale} dir={locale === "ar" ? "rtl" : "ltr"}><AccessState title={t.login}
      message={t.loginMessage} loginLabel={t.loginButton} returnTo={newPath} /></main>;
  }
  if (!user.data?.roles.includes("MAIL_OFFICE")) {
    return <main className="registry-page" lang={locale} dir={locale === "ar" ? "rtl" : "ltr"}>
      <Link className="back-link" href={homePath}>{locale === "ar" ? "→" : "←"} {t.home}</Link>
      <section className="empty-state">
        {user.state === "error" ? <p role="alert">{user.message}</p> : <>
          <h1>{t.denied}</h1>
          <p>{t.deniedMessage}</p>
        </>}
      </section>
    </main>;
  }
  const followed = followUpId ? await getCorrespondence(followUpId, token) : null;
  const source = followed?.state === "ready" ? followed.data : null;
  const isClosed = source && ["CLOSED_WITH_REPLY", "CLOSED_WITHOUT_REPLY", "CLOSED"].includes(source.status);
  if (followUpId && !isClosed) {
    return <main className="registry-page" lang={locale} dir={locale === "ar" ? "rtl" : "ltr"}><Link className="back-link" href={registerPath}>{locale === "ar" ? "→" : "←"} {t.back}</Link>
      <section className="empty-state"><h1>{t.followUnavailable}</h1><p>{t.followUnavailableMessage}</p></section>
    </main>;
  }
  const selected = contactId ? await getDirectoryContact(contactId, token) : null;
  const contact = selected?.state === "ready" ? selected.data : source?.sender.contact;
  const roles = user.data.roles;
  const canRestricted = roles.some(role => ["CLEARANCE_RESTRICTED", "CLEARANCE_CONFIDENTIAL", "CLEARANCE_HIGHLY_CONFIDENTIAL"].includes(role));
  const canConfidential = roles.some(role => ["CLEARANCE_CONFIDENTIAL", "CLEARANCE_HIGHLY_CONFIDENTIAL"].includes(role));
  const canHighlyConfidential = roles.includes("CLEARANCE_HIGHLY_CONFIDENTIAL");
  const levels = ["NORMAL", "RESTRICTED", "CONFIDENTIAL", "HIGHLY_CONFIDENTIAL"];
  const minimumLevel = source ? levels.indexOf(source.confidentiality) : 0;
  return <main className="registry-page" lang={locale} dir={locale === "ar" ? "rtl" : "ltr"}>
    <Link className="back-link" href={registerPath}>{locale === "ar" ? "→" : "←"} {t.back}</Link>
    <div className="registry-header"><div><p className="eyebrow">{t.eyebrow}</p><h1>{source ? t.followTitle : t.title}</h1><p className="page-intro">{source ? t.followIntro(source.reference) : t.intro}</p></div></div>
    {error && <p className="form-error" role="alert">{error === "habilitation"
      ? t.clearanceError
      : error === "suivi" ? t.followError
      : t.error}</p>}
    <form className="entry-form panel" action={registerIncoming}>
      {locale === "ar" && <input type="hidden" name="lang" value="ar" />}
      {source && <input type="hidden" name="follow_up_to_id" value={source.id} />}
      <div className="form-grid">
        <label>{t.subject}<input name="subject" required maxLength={500} defaultValue={source ? t.followSubject(source.subject).slice(0, 500) : ""} /></label>
        <label>{t.externalReference}<input name="external_reference" maxLength={200} /></label>
        <label>{t.receivedAt}<input name="received_at" type="datetime-local" required /></label>
        <label>{t.channel}<select name="channel" defaultValue="COURRIER"><option value="COURRIER">{t.mail}</option><option value="EMAIL">{t.email}</option><option value="DEPOT">{t.deposit}</option><option value="AUTRE">{t.other}</option></select></label>
        <label>{t.priority}<select name="priority" defaultValue="NORMAL"><option value="NORMAL">{t.normal}</option><option value="HIGH">{t.high}</option><option value="URGENT">{t.urgent}</option></select></label>
        <label>{t.confidentiality}<select name="confidentiality" defaultValue={source?.confidentiality ?? "NORMAL"} aria-describedby="confidentiality-help">{minimumLevel === 0 && <option value="NORMAL">{t.normal}</option>}{canRestricted && minimumLevel <= 1 && <option value="RESTRICTED">{t.restricted}</option>}{canConfidential && minimumLevel <= 2 && <option value="CONFIDENTIAL">{t.confidential}</option>}{canHighlyConfidential && <option value="HIGHLY_CONFIDENTIAL">{t.highlyConfidential}</option>}</select></label>
        <p id="confidentiality-help" className="detail-copy">{t.confidentialityHelp}</p>
        <label>{t.sender}<input name="sender_name" required maxLength={300} defaultValue={contact?.name ?? ""} /></label>
        <label>{t.senderOrganization}<input name="sender_organization" maxLength={300} defaultValue={contact?.organization ?? ""} /></label>
        <label>{t.senderEmail}<input name="sender_email" type="email" maxLength={320} defaultValue={contact?.email ?? ""} /></label>
      </div>
      <label>{t.summary}<textarea name="summary" rows={5} maxLength={10000} /></label>
      <div className="form-actions"><Link className="secondary-button" href={registerPath}>{t.cancel}</Link><button className="primary-button dark" type="submit">{t.submit}</button></div>
    </form>
  </main>;
}
