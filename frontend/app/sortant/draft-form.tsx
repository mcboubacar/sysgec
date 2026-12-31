import { redirect } from "next/navigation";
import type { OutgoingCorrespondence } from "../../lib/api";
import { DraftEditor } from "./draft-editor";
import { checkOutgoingSession } from "./outgoing-session";
import { withUiLocale, type UiLocale } from "../../lib/locale-url";

export function DraftForm({ item, authorId, locale = "fr" }: { item: OutgoingCorrespondence; authorId: string; locale?: UiLocale }) {
  const { id, row_version: version } = item;
  const currentUrl = withUiLocale(`/sortant?ouvrir=1&courrier=${encodeURIComponent(id)}`, locale);

  async function verifyAction() {
    "use server";
    return (await checkOutgoingSession(authorId)).status;
  }

  async function saveAction(data: FormData): Promise<number> {
    "use server";
    const session = await checkOutgoingSession(authorId);
    if (session.status !== 200) return session.status;
    const command = data.get("command");
    if (command !== "versions" && command !== "submit") return 422;
    const text = data.get("content_text");
    if (command === "versions" && (typeof text !== "string" || !text.trim() || text.length > 100000)) {
      return 422;
    }
    const base = process.env.SYSGEC_INTERNAL_API_URL ?? "http://backend:8000";
    const response = await fetch(`${base}/api/v1/outgoing/${encodeURIComponent(id)}/${command}`, {
      method: "POST",
      headers: { Authorization: `Bearer ${session.token}`, "Content-Type": "application/json" },
      body: JSON.stringify({
        expected_row_version: version,
        ...(command === "versions" ? { content_text: text } : {}),
      }),
    }).catch(() => null);
    if (!response?.ok) return response?.status ?? 503;
    redirect(`${currentUrl}&ok=1`);
  }

  // Le navigateur expose toujours des LF dans la valeur du champ multiligne.
  const initialText = (item.content_text ?? "").replace(/\r\n?/g, "\n");
  return <DraftEditor key={version} initialText={initialText}
    documentVersion={item.current_version_number} currentUrl={currentUrl} locale={locale}
    verifyAction={verifyAction} saveAction={saveAction} />;
}
