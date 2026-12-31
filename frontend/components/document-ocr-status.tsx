import { redirect } from "next/navigation";
import { getDocumentStatus } from "../lib/api";
import { getAccessToken } from "../lib/session";
import { documentTranslations } from "../lib/document-translations";
import type { UiLocale } from "../lib/locale-url";

async function retryOcr(documentId: string, returnPath: string) {
  "use server";
  const token = await getAccessToken();
  if (!token) redirect(`/api/auth/login?returnTo=${encodeURIComponent(returnPath)}`);
  const api = process.env.SYSGEC_INTERNAL_API_URL ?? "http://backend:8000";
  const response = await fetch(`${api}/api/v1/documents/${encodeURIComponent(documentId)}/retry-ocr`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    cache: "no-store",
  }).catch(() => null);
  if (response?.status === 401) redirect(`/api/auth/login?returnTo=${encodeURIComponent(returnPath)}`);
  const outcome = response?.ok ? "queued" : response?.status === 403 ? "forbidden" : "failed";
  const target = new URL(returnPath, "http://sysgec.local");
  target.searchParams.set("ocr", outcome);
  redirect(target.pathname + target.search + "#contenu-courrier");
}

export async function DocumentOcrStatus({ documentId, token, canRetry, returnPath, notice, locale = "fr" }: {
  documentId: string;
  token?: string;
  canRetry: boolean;
  returnPath: string;
  notice?: string;
  locale?: UiLocale;
}) {
  const t = documentTranslations[locale];
  const result = await getDocumentStatus(documentId, token);
  if (result.state !== "ready") {
    return <p>{t.ocrUnavailable}</p>;
  }
  const document = result.data;
  const labels = {
    NOT_REQUESTED: t.ocrNotRequested, QUEUED: t.ocrQueued, PROCESSING: t.ocrProcessing,
    COMPLETED: t.ocrCompleted, FAILED: t.ocrFailed,
  };
  return <div>
    <p role="status">{document.security_status === "CLEAN"
      ? labels[document.ocr_status]
      : t.ocrBlocked}</p>
    {notice === "queued" && <p role="status">{t.ocrRetryQueued}</p>}
    {notice === "forbidden" && <p role="alert">{t.ocrRetryDenied}</p>}
    {notice === "failed" && <p role="alert">{t.ocrRetryFailed}</p>}
    {canRetry && document.security_status === "CLEAN" && document.ocr_status === "FAILED" &&
      <form action={retryOcr.bind(null, documentId, returnPath)}>
        <button className="secondary-button" type="submit">{t.ocrRetry}</button>
      </form>}
  </div>;
}
