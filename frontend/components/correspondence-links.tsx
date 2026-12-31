import Link from "next/link";
import { redirect } from "next/navigation";
import { getAccessToken } from "../lib/session";
import { documentTranslations } from "../lib/document-translations";
import { withUiLocale, type UiLocale } from "../lib/locale-url";

type Relation = "REPLY_TO" | "FOLLOW_UP_TO" | "REMINDER_OF" | "RELATED_TO";
type Linked = {
  correspondence_id: string;
  reference: string;
  subject: string;
  correspondence_type: "INCOMING" | "OUTGOING";
  relation: Relation;
  direction: "source_to_target" | "target_to_source";
  archived: boolean;
};

async function addLink(id: string, version: number, returnPath: string, data: FormData) {
  "use server";
  const token = await getAccessToken();
  let result = "failed";
  if (token) {
    const api = process.env.SYSGEC_INTERNAL_API_URL ?? "http://backend:8000";
    const response = await fetch(`${api}/api/v1/correspondences/${encodeURIComponent(id)}/links`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
      body: JSON.stringify({
        expected_row_version: version,
        target_reference: String(data.get("target_reference") ?? "").trim(),
        relation: String(data.get("relation") ?? ""),
      }),
      cache: "no-store",
    }).catch(() => null);
    result = response?.ok ? "saved" : response?.status === 409 ? "conflict" : response?.status === 404 ? "missing" : "failed";
  }
  const target = new URL(returnPath, "http://sysgec.local");
  target.searchParams.set("links", result);
  redirect(target.pathname + target.search + "#courriers-lies");
}

export async function CorrespondenceLinks({ id, version, token, editable, returnPath, notice, locale = "fr" }: {
  id: string;
  version: number;
  token: string | undefined;
  editable: boolean;
  returnPath: string;
  notice?: string;
  locale?: UiLocale;
}) {
  const t = documentTranslations[locale];
  const labels: Record<Relation, string> = {
    REPLY_TO: t.reply, FOLLOW_UP_TO: t.followUp, REMINDER_OF: t.reminder, RELATED_TO: t.related,
  };
  if (!token) return null;
  const api = process.env.SYSGEC_INTERNAL_API_URL ?? "http://backend:8000";
  const response = await fetch(`${api}/api/v1/correspondences/${encodeURIComponent(id)}/links`, {
    headers: { Authorization: `Bearer ${token}` }, cache: "no-store",
  }).catch(() => null);
  if (!response?.ok) return null;
  const links = await response.json() as Linked[];
  return <section id="courriers-lies" className="panel" aria-label={t.links} lang={locale} dir={locale === "ar" ? "rtl" : "ltr"}>
    <h2>{t.links}</h2>
    {links.length ? <ul className="keyword-list">{links.map((item) => {
      const href = item.archived ? `/archives?reference=${encodeURIComponent(item.reference)}`
        : item.correspondence_type === "INCOMING" ? `/registre/${encodeURIComponent(item.correspondence_id)}`
          : `/sortant?ouvrir=1&courrier=${encodeURIComponent(item.correspondence_id)}`;
      return <li key={`${item.correspondence_id}:${item.relation}`}>
        <span>{labels[item.relation]} · {item.direction === "target_to_source" ? t.source : t.target}</span>{" "}
        <Link href={withUiLocale(href, locale)}><bdi>{item.reference}</bdi></Link> — {item.subject}
      </li>;
    })}</ul> : <p>{t.noLinks}</p>}
    {notice === "saved" && <p role="status">{t.linkSaved}</p>}
    {notice === "conflict" && <p role="alert">{t.linkConflict}</p>}
    {notice === "missing" && <p role="alert">{t.linkMissing}</p>}
    {notice === "failed" && <p role="alert">{t.linkFailed}</p>}
    {editable && <form className="entry-form" action={addLink.bind(null, id, version, returnPath)}>
      <label>{t.linkedReference}<input name="target_reference" maxLength={100} required /></label>
      <label>{t.relation}<select name="relation" required defaultValue="RELATED_TO">
        <option value="RELATED_TO">{t.related}</option>
        <option value="FOLLOW_UP_TO">{t.followUp}</option>
        <option value="REMINDER_OF">{t.reminder}</option>
      </select></label>
      <button className="primary-button dark" type="submit">{t.linkSubmit}</button>
    </form>}
  </section>;
}
