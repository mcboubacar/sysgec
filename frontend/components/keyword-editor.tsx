import { redirect } from "next/navigation";
import { getCorrespondenceKeywords } from "../lib/api";
import { getAccessToken } from "../lib/session";
import { documentTranslations } from "../lib/document-translations";
import type { UiLocale } from "../lib/locale-url";

async function saveKeywords(id: string, version: number, returnPath: string, data: FormData) {
  "use server";
  const token = await getAccessToken();
  const values = String(data.get("keywords") ?? "").split(/\r?\n/).map((value) => value.trim()).filter(Boolean);
  let result = "failed";
  if (token && values.length <= 20) {
    const api = process.env.SYSGEC_INTERNAL_API_URL ?? "http://backend:8000";
    const response = await fetch(`${api}/api/v1/correspondences/${encodeURIComponent(id)}/keywords`, {
      method: "PUT",
      headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
      body: JSON.stringify({ expected_row_version: version, keywords: values }),
      cache: "no-store",
    }).catch(() => null);
    result = response?.ok ? "saved" : response?.status === 409 ? "stale" : "failed";
  }
  const target = new URL(returnPath, "http://sysgec.local");
  target.searchParams.set("keywords", result);
  redirect(target.pathname + target.search + target.hash);
}

export async function KeywordEditor({ id, version, token, editable, returnPath, notice, locale = "fr" }: {
  id: string;
  version: number;
  token: string | undefined;
  editable: boolean;
  returnPath: string;
  notice?: string;
  locale?: UiLocale;
}) {
  const t = documentTranslations[locale];
  const result = await getCorrespondenceKeywords(id, token);
  if (result.state !== "ready") return null;
  return <section className="panel keyword-editor" aria-label={t.keywords} lang={locale} dir={locale === "ar" ? "rtl" : "ltr"}>
    <h2>{t.keywords}</h2>
    {result.data.length ? <ul className="keyword-list">{result.data.map((word) => <li key={word}>{word}</li>)}</ul>
      : <p>{t.noKeywords}</p>}
    {notice === "saved" && <p role="status">{t.keywordsSaved}</p>}
    {notice === "stale" && <p role="alert">{t.keywordsStale}</p>}
    {notice === "failed" && <p role="alert">{t.keywordsFailed}</p>}
    {editable && <form className="entry-form" action={saveKeywords.bind(null, id, version, returnPath)}>
      <label>{t.oneKeyword}<textarea name="keywords" rows={3} maxLength={2200} defaultValue={result.data.join("\n")} /></label>
      <button className="primary-button dark" type="submit">{t.saveKeywords}</button>
    </form>}
  </section>;
}
