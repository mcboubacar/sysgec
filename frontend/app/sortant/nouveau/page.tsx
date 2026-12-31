import Link from "next/link";
import { redirect } from "next/navigation";
import { AccessState } from "../../../components/portal-page";
import { getCorrespondence, getCurrentUser, getDirectoryContact, type OutgoingCorrespondence } from "../../../lib/api";
import { getAccessToken } from "../../../lib/session";
import { checkOutgoingSession } from "../outgoing-session";
import { OutgoingForm } from "./outgoing-form";
import { outgoingFormTranslations } from "../../../lib/form-translations";
import { withUiLocale, type UiLocale } from "../../../lib/locale-url";

function additionalContacts(formData: FormData, prefix: "extra_recipient" | "copy", maximum: number) {
  const names = formData.getAll(`${prefix}_name`);
  const organizations = formData.getAll(`${prefix}_organization`);
  const emails = formData.getAll(`${prefix}_email`);
  if (names.length > maximum || names.length !== organizations.length || names.length !== emails.length) return null;
  const contacts = names.map((name, index) => ({
    name: String(name).trim(),
    organization: String(organizations[index]).trim() || null,
    email: String(emails[index]).trim() || null,
    phone: null,
  }));
  return contacts.every((contact) => contact.name.length > 0 && contact.name.length <= 300 &&
    (!contact.organization || contact.organization.length <= 300) && (!contact.email || contact.email.length <= 320))
    ? contacts : null;
}

async function initiateOutgoing(token: string, replyTo: string | undefined, locale: UiLocale, formData: FormData): Promise<number> {
  const date = new Date(String(formData.get("letter_date") ?? ""));
  if (Number.isNaN(date.getTime())) return 422;
  const extraRecipients = additionalContacts(formData, "extra_recipient", 49);
  const copies = additionalContacts(formData, "copy", 50);
  if (!extraRecipients || !copies) return 422;
  const response = await fetch(`${process.env.SYSGEC_INTERNAL_API_URL ?? "http://localhost:8000"}/api/v1/outgoing`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
    body: JSON.stringify({
      subject: String(formData.get("subject") ?? ""),
      summary: String(formData.get("summary") ?? "") || null,
      letter_date: date.toISOString(),
      origin: replyTo ? "REPLY" : "SPONTANEOUS",
      draft_text: String(formData.get("draft_text") ?? ""),
      recipients: [{
        name: String(formData.get("recipient_name") ?? ""),
        organization: String(formData.get("recipient_organization") ?? "") || null,
        email: String(formData.get("recipient_email") ?? "") || null,
        phone: null,
      }, ...extraRecipients],
      copies,
      reply_to_ids: replyTo ? [replyTo] : [],
    }),
    cache: "no-store",
  }).catch(() => null);

  if (!response?.ok) return response?.status ?? 503;
  if (!replyTo) redirect(withUiLocale("/sortant?created=1", locale));
  const draft = await response.json().catch(() => null) as OutgoingCorrespondence | null;
  if (!draft?.id) return 503;
  redirect(withUiLocale(`/sortant?ouvrir=1&courrier=${encodeURIComponent(draft.id)}&ok=reponse`, locale));
}

export default async function NewOutgoingPage({ searchParams }: {
  searchParams: Promise<{ error?: string; repondre_a?: string; contact?: string; lang?: string }>;
}) {
  const { error, repondre_a: replyTo, contact: contactId, lang } = await searchParams;
  const locale = lang === "ar" ? "ar" : "fr";
  const t = outgoingFormTranslations[locale];
  const token = await getAccessToken();
  const user = await getCurrentUser(token);
  if (user.state === "unauthenticated" && user.status !== 403) {
    const returnTo = withUiLocale(replyTo ? `/sortant/nouveau?repondre_a=${encodeURIComponent(replyTo)}` : contactId ? `/sortant/nouveau?contact=${encodeURIComponent(contactId)}` : "/sortant/nouveau", locale);
    return <main className="registry-page" lang={locale} dir={locale === "ar" ? "rtl" : "ltr"}><AccessState title={t.login}
      message={t.loginMessage} loginLabel={t.loginButton} returnTo={returnTo} /></main>;
  }
  if (!user.data?.can_create_outgoing) {
    return <main className="registry-page" lang={locale} dir={locale === "ar" ? "rtl" : "ltr"}>
      <Link className="back-link" href={withUiLocale("/", locale)}>{locale === "ar" ? "→" : "←"} {t.home}</Link>
      <section className="empty-state">
        {user.state === "error" ? <p role="alert">{user.message}</p> : <>
          <h1>{t.denied}</h1>
          <p>{t.deniedMessage}</p>
        </>}
      </section>
    </main>;
  }
  const source = replyTo ? await getCorrespondence(replyTo, token) : null;
  const selected = !replyTo && contactId ? await getDirectoryContact(contactId, token) : null;
  const contact = selected?.state === "ready" ? selected.data : null;
  const incoming = source?.data;
  const allowed = !replyTo || incoming?.can_create_reply;
  const backPath = withUiLocale(replyTo ? `/registre/${encodeURIComponent(replyTo)}` : "/sortant", locale);
  const sender = incoming?.sender.contact;
  const authorId = user.data.user_id;

  async function verifyAction() {
    "use server";
    return (await checkOutgoingSession(authorId)).status;
  }

  async function createAction(data: FormData) {
    "use server";
    const session = await checkOutgoingSession(authorId);
    if (session.status !== 200) return session.status;
    return initiateOutgoing(session.token, replyTo, locale, data);
  }

  return <main className="registry-page" lang={locale} dir={locale === "ar" ? "rtl" : "ltr"}>
    <Link className="back-link" href={backPath}>{locale === "ar" ? "→" : "←"} {replyTo ? t.replyBack : t.back}</Link>
    <div className="registry-header"><div><p className="eyebrow">{t.eyebrow}</p><h1>{replyTo ? t.replyTitle : t.title}</h1>
      <p className="page-intro">{incoming ? t.replyIntro(incoming.reference) : !replyTo && t.intro}</p>
    </div></div>
    {source?.state === "unauthenticated" && source.status !== 403 && replyTo ? (
      <AccessState title={t.replyLogin} message={t.replyLoginMessage} loginLabel={t.loginButton}
        returnTo={withUiLocale(`/sortant/nouveau?repondre_a=${encodeURIComponent(replyTo)}`, locale)} />
    ) : !allowed ? (
      <section className="empty-state"><h2>{source?.state === "error" && source.status !== 404 ? t.unavailable : t.forbidden}</h2>
        <p>{source?.state === "error" && source.status !== 404 ? t.retry : t.forbiddenMessage}</p>
      </section>
    ) : <OutgoingForm key={`${authorId}:${replyTo ?? ""}`} backPath={backPath} reply={Boolean(replyTo)}
      locale={locale}
      initialStatus={error === "refus" ? 403 : error === "etat" ? 409 : error ? 422 : 0}
      initialFields={{
        subject: incoming ? `${locale === "ar" ? "رد: " : "Re : "}${incoming.subject}`.slice(0, 500) : "",
        recipient_name: sender?.name ?? contact?.name ?? "",
        recipient_organization: sender?.organization ?? contact?.organization ?? "",
        recipient_email: sender?.email ?? contact?.email ?? "",
      }}
      createAction={createAction} verifyAction={verifyAction} />}
  </main>;
}
