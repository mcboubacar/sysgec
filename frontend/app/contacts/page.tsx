import Link from "next/link";
import { redirect } from "next/navigation";
import { AccessState, PortalPage } from "../../components/portal-page";
import { getCurrentUser, getDirectoryContact, getDirectoryContacts, saveDirectoryContact } from "../../lib/api";
import { getAccessToken } from "../../lib/session";
import { contactTranslations } from "../../lib/directory-report-translations";
import { withUiLocale } from "../../lib/locale-url";

const path = "/contacts";

async function saveContact(data: FormData) {
  "use server";
  const locale = data.get("lang") === "ar" ? "ar" : "fr";
  const returnPath = withUiLocale(path, locale);
  const token = await getAccessToken();
  if (!token) redirect(`/api/auth/login?returnTo=${encodeURIComponent(returnPath)}`);
  const id = String(data.get("id") ?? "").trim();
  const contact = {
    name: String(data.get("name") ?? "").trim(),
    organization: String(data.get("organization") ?? "").trim() || null,
    email: String(data.get("email") ?? "").trim() || null,
    phone: String(data.get("phone") ?? "").trim() || null,
  };
  const response = await saveDirectoryContact(token, contact, id || undefined).catch(() => null);
  if (response?.status === 401) redirect(`/api/auth/login?returnTo=${encodeURIComponent(returnPath)}`);
  redirect(withUiLocale(`${path}?enregistrement=${response?.ok ? "ok" : "echec"}`, locale));
}

export default async function ContactsPage({ searchParams }: {
  searchParams: Promise<{ q?: string; page?: string; modifier?: string; enregistrement?: string; lang?: string }>;
}) {
  const query = await searchParams;
  const locale = query.lang === "ar" ? "ar" : "fr";
  const t = contactTranslations[locale];
  const listPath = withUiLocale(path, locale);
  const token = await getAccessToken();
  const me = await getCurrentUser(token);
  const allowed = Boolean(me.data && (me.data.can_create_outgoing || me.data.roles.includes("FUNCTIONAL_ADMIN")));
  const canManage = Boolean(me.data?.roles.some((role) => ["MAIL_OFFICE", "FUNCTIONAL_ADMIN"].includes(role)));
  const q = (query.q ?? "").slice(0, 100).trim();
  const page = Math.max(1, Number.parseInt(query.page ?? "1", 10) || 1);
  const contacts = allowed ? await getDirectoryContacts(token, q, (page - 1) * 50) : null;
  const editing = canManage && query.modifier ? await getDirectoryContact(query.modifier, token) : null;

  return <PortalPage eyebrow={t.eyebrow} title={t.title} intro={t.intro} backLabel={t.back} language={locale}>
    <div lang={locale} dir={locale === "ar" ? "rtl" : "ltr"}>
    {me.state === "unauthenticated" ? <AccessState title={t.login} message={t.loginMessage} loginLabel={t.loginButton} returnTo={listPath} />
      : !allowed ? <section className="empty-state"><h2>{t.denied}</h2><p>{t.deniedMessage}</p></section>
      : <>
        {query.enregistrement === "ok" && <p role="status">{t.saved}</p>}
        {query.enregistrement === "echec" && <p role="alert">{t.failed}</p>}
        {canManage && <section className="panel" aria-labelledby="contact-form-title">
          <h2 id="contact-form-title">{editing?.state === "ready" ? t.editTitle : t.addTitle}</h2>
          <form className="entry-form" action={saveContact}>
            <input type="hidden" name="id" value={editing?.state === "ready" ? editing.data.id : ""} />
            {locale === "ar" && <input type="hidden" name="lang" value="ar" />}
            <div className="form-grid">
              <label>{t.name}<input name="name" required maxLength={300} defaultValue={editing?.state === "ready" ? editing.data.name : ""} /></label>
              <label>{t.organization}<input name="organization" maxLength={300} defaultValue={editing?.state === "ready" ? editing.data.organization ?? "" : ""} /></label>
              <label>{t.email}<input name="email" type="email" maxLength={320} defaultValue={editing?.state === "ready" ? editing.data.email ?? "" : ""} /></label>
              <label>{t.phone}<input name="phone" maxLength={50} defaultValue={editing?.state === "ready" ? editing.data.phone ?? "" : ""} /></label>
            </div>
            <div className="form-actions"><button className="primary-button dark" type="submit">{t.save}</button>{editing?.state === "ready" && <Link className="secondary-button" href={listPath}>{t.cancel}</Link>}</div>
          </form>
        </section>}
        <section className="panel" aria-labelledby="contact-list-title">
          <h2 id="contact-list-title">{t.list}</h2>
          <form className="entry-form" method="get">{locale === "ar" && <input type="hidden" name="lang" value="ar" />}<label>{t.searchLabel}<input name="q" defaultValue={q} maxLength={100} /></label><button className="secondary-button" type="submit">{t.search}</button></form>
          {contacts?.state !== "ready" ? <p role="alert">{t.unavailable}</p>
            : contacts.data.length === 0 ? <p>{t.empty}</p>
              : <div className="table-scroll"><table><thead><tr><th>{t.name}</th><th>{t.organization}</th><th>{t.email}</th><th>{t.use}</th></tr></thead><tbody>
                {contacts.data.map((contact) => <tr key={contact.id}><td dir="auto">{contact.name}</td><td dir="auto">{contact.organization ?? "—"}</td><td dir="auto">{contact.email ?? "—"}</td><td>
                  <Link href={withUiLocale(`/registre/nouveau?contact=${encodeURIComponent(contact.id)}`, locale)}>{t.sender}</Link>{" · "}
                  <Link href={withUiLocale(`/sortant/nouveau?contact=${encodeURIComponent(contact.id)}`, locale)}>{t.recipient}</Link>
                  {canManage && <> · <Link href={withUiLocale(`${path}?modifier=${encodeURIComponent(contact.id)}`, locale)}>{t.edit}</Link></>}
                </td></tr>)}
              </tbody></table></div>}
          {contacts?.state === "ready" && <div className="form-actions">{page > 1 && <Link className="secondary-button" href={withUiLocale(`${path}?q=${encodeURIComponent(q)}&page=${page - 1}`, locale)}>{t.previous}</Link>}{contacts.data.length === 50 && <Link className="secondary-button" href={withUiLocale(`${path}?q=${encodeURIComponent(q)}&page=${page + 1}`, locale)}>{t.next}</Link>}</div>}
        </section>
      </>}
    </div>
  </PortalPage>;
}
