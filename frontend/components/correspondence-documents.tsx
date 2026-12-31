import Link from "next/link";
import { redirect } from "next/navigation";
import { getCorrespondenceDocuments } from "../lib/api";
import { getAccessToken } from "../lib/session";
import { documentTranslations } from "../lib/document-translations";
import type { UiLocale } from "../lib/locale-url";

const pageSize = 20;

async function uploadAttachment(id: string, returnPath: string, data: FormData) {
  "use server";
  const token = await getAccessToken();
  if (!token) redirect(`/api/auth/login?returnTo=${encodeURIComponent(returnPath)}`);
  const file = data.get("file");
  let outcome = "missing";
  if (file instanceof File && file.size) {
    const upload = new FormData();
    upload.set("file", file);
    const api = process.env.SYSGEC_INTERNAL_API_URL ?? "http://backend:8000";
    const response = await fetch(`${api}/api/v1/correspondences/${encodeURIComponent(id)}/attachments`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
      body: upload,
      cache: "no-store",
    }).catch(() => null);
    if (response?.status === 401) redirect(`/api/auth/login?returnTo=${encodeURIComponent(returnPath)}`);
    if (response?.ok) {
      const saved = await response.json() as { security_status: string };
      outcome = saved.security_status === "CLEAN" ? "saved" : "quarantined";
    } else {
      outcome = response?.status === 403 ? "forbidden"
        : response?.status === 409 ? "closed"
        : response?.status === 415 ? "format" : "failed";
    }
  }
  const url = new URL(returnPath, "http://sysgec.local");
  url.searchParams.set("piece", outcome);
  url.hash = "pieces-courrier";
  redirect(url.pathname + url.search + url.hash);
}

export async function CorrespondenceDocuments({ id, token, excludeId, pageParam, returnPath, canUpload, notice, locale = "fr" }: {
  id: string;
  token?: string;
  excludeId?: string | null;
  pageParam?: string | string[];
  returnPath: string;
  canUpload?: boolean;
  notice?: string;
  locale?: UiLocale;
}) {
  const t = documentTranslations[locale];
  const requestedPage = typeof pageParam === "string" && /^\d+$/.test(pageParam)
    ? Number(pageParam) : 1;
  const page = requestedPage >= 1 && requestedPage <= Math.floor(2_147_483_647 / pageSize)
    ? requestedPage : 1;
  const result = await getCorrespondenceDocuments(id, token, (page - 1) * pageSize, pageSize + 1, excludeId ?? undefined);
  const href = (nextPage: number) => {
    const url = new URL(returnPath, "http://sysgec.local");
    url.searchParams.set("pieces", String(nextPage));
    url.hash = "pieces-courrier";
    return url.pathname + url.search + url.hash;
  };

  return <section className="panel" id="pieces-courrier" aria-labelledby="pieces-courrier-titre" lang={locale} dir={locale === "ar" ? "rtl" : "ltr"}>
    <h2 id="pieces-courrier-titre">{t.pieces}</h2>
    {notice === "saved" && <p role="status">{t.pieceSaved}</p>}
    {notice === "quarantined" && <p role="alert">{t.pieceQuarantined}</p>}
    {notice === "forbidden" && <p role="alert">{t.pieceForbidden}</p>}
    {notice === "closed" && <p role="alert">{t.pieceClosed}</p>}
    {notice === "format" && <p role="alert">{t.pieceFormat}</p>}
    {notice === "missing" && <p role="alert">{t.pieceMissing}</p>}
    {notice === "failed" && <p role="alert">{t.pieceFailed}</p>}
    {result.state === "ready" ? result.data.length ? <>
      <ul>
        {result.data.slice(0, pageSize).map((document) => {
          const available = document.security_status === "CLEAN";
          const url = `/api/documents/${encodeURIComponent(document.id)}`;
          return <li key={document.id}>
            <strong>{document.original_filename}</strong>{" · "}
            {(document.size_bytes / 1024).toLocaleString(locale === "ar" ? "ar" : "fr-FR", { maximumFractionDigits: 0 })} {t.sizeUnit}
            {available ? <span className="document-actions">
              {document.mime_type === "application/pdf" &&
                <a href={url} target="_blank" rel="noopener noreferrer" aria-label={`${t.show} ${document.original_filename}`}>{t.show}</a>}
              <a href={`${url}?download=1`} aria-label={`${t.download} ${document.original_filename}`}>{t.download}</a>
            </span> : <span> · {t.unavailablePiece}</span>}
          </li>;
        })}
      </ul>
      {(page > 1 || result.data.length > pageSize) && <nav aria-label={t.piecePages} className="document-actions">
        {page > 1 && <Link href={href(page - 1)} prefetch={false}>{t.previousPieces}</Link>}
        <span>{t.page} {page}</span>
        {result.data.length > pageSize && <Link href={href(page + 1)} prefetch={false}>{t.nextPieces}</Link>}
      </nav>}
    </> : <p>{page === 1 ? t.noPieces : t.noPiecesPage}</p>
      : result.status === 403 ? <p>{t.piecesDenied}</p>
      : result.state === "unauthenticated" ? <p>{t.piecesLogin}</p>
      : <p>{t.piecesUnavailable}</p>}
    {canUpload && result.state === "ready" && <form className="entry-form" action={uploadAttachment.bind(null, id, returnPath)}>
      <label>{t.addPiece}
        <input name="file" type="file" accept=".pdf,.png,.jpg,.jpeg,.tif,.tiff,.docx,.xlsx" required />
      </label>
      <button className="secondary-button" type="submit">{t.add}</button>
    </form>}
  </section>;
}
