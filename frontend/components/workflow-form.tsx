import type { ReactNode } from "react";
import { redirect } from "next/navigation";
import { getAccessToken } from "../lib/session";
import { withUiLocale, type UiLocale } from "../lib/locale-url";

type Command = "assign" | "start" | "close-without-reply" | "prepare-reply" | "submit-routing" |
  "reassign" |
  "archive" | "close" | "attach-reply" | "close-with-reply" | "dispatch" | "approve" | "reject" | "request-signature" | "sign" | "scan-archive" | "register" | "complete-contribution" | "request-contribution";

export function WorkflowForm({ id, version, command, outgoing, signaturePage, label, children, locale = "fr" }: {
  id: string; version: number; command: Command; outgoing?: boolean; signaturePage?: number; label: string; children?: ReactNode; locale?: UiLocale;
}) {
  async function run(data: FormData) {
    "use server";
    const go = (target: string): never => redirect(withUiLocale(target, locale));
    const login = (target: string): never => redirect("/api/auth/login?returnTo=" + encodeURIComponent(withUiLocale(target, locale)));
    const token = await getAccessToken();
    const contribution = command === "complete-contribution";
    const request = command === "request-contribution";
    const page = contribution ? "/bannettes/contributions/" + encodeURIComponent(id) : outgoing ? "/sortant" : "/registre/" + id;
    const signatureQuery = command === "sign" && signaturePage
      ? `file=signature${signaturePage > 1 ? `&page=${signaturePage}` : ""}&`
      : "";
    if (!token) {
      if (locale === "ar" || contribution || request) login(page);
      redirect("/connexion");
    }
    const base = (process.env.SYSGEC_INTERNAL_API_URL ?? "http://backend:8000") + "/api/v1/";
    const headers = { Authorization: "Bearer " + token };
    const body: Record<string, unknown> = {expected_row_version: version};
    for (const key of ["organizational_unit_id", "assigned_user_id", "purpose", "reason", "comment", "official_number", "proof_reference", "retention_rule"]) {
      if (data.has(key)) body[key] = data.get(key);
    }
    if (typeof body.reason === "string") {
      body.reason = body.reason.trim();
      if (!body.reason) go(page + "?error=motif");
    }
    const justification = data.get("missing_document_reason");
    if (command === "archive" && typeof justification === "string" && justification.trim()) {
      body.missing_document_reason = justification.trim();
    }
    const operation = command === "assign" && body.purpose === "INFORMATION" ? "assign-copy" : command;
    if (contribution) {
      const text = data.get("response_text");
      if (typeof text !== "string" || !text.trim() || text.trim().length > 20000) {
        return go(page + "?error=422");
      }
      body.response_text = text.trim();
    }
    if (request) {
      const target = data.get("target_unit_id");
      const text = data.get("request_text");
      const dueDate = data.get("due_date");
      if (typeof target !== "string" || !target || typeof text !== "string" || !text.trim() || text.trim().length > 10000) {
        return go(page + "?error=contribution-fields");
      }
      body.target_unit_id = target;
      body.request_text = text.trim();
      if (dueDate) {
        if (typeof dueDate !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(dueDate)) {
          go(page + "?error=contribution-date");
        }
        const deadline = new Date(`${dueDate}T23:59:59Z`);
        if (Number.isNaN(deadline.getTime()) || deadline.toISOString().slice(0, 10) !== dueDate) {
          go(page + "?error=contribution-date");
        }
        body.due_at = deadline.toISOString();
      }
    }
    if (command === "dispatch") {
      const proof = data.get("proof_reference");
      if (typeof proof !== "string" || !proof.trim()) return go(page + "?error=proof");
      body.proof_reference = proof.trim();
      body.dispatched_at = new Date().toISOString();
    }
    if (command === "sign" || command === "scan-archive") {
      const upload = new FormData();
      const file = data.get("file");
      if (!(file instanceof File) || !file.size) return go(page + "?" + signatureQuery + "error=piece");
      upload.set("file", file);
      const res = await fetch(base + "correspondences/" + id + "/documents", {method:"POST", headers, body:upload});
      if (res.status === 401) login(page + (signatureQuery ? "?" + signatureQuery.slice(0, -1) : ""));
      if (!res.ok) go(page + "?" + signatureQuery + (res.status === 403 ? "error=403" : "error=piece"));
      body.document_id = (await res.json()).id;
    }
    let response: Response;
    try {
      const resource = command === "scan-archive" ? "incoming/" : outgoing && command !== "archive" ? "outgoing/" : "correspondences/";
      response = await fetch(base + resource + id + "/" + operation, {
        method:"POST", headers:{...headers, "Content-Type":"application/json"}, body:JSON.stringify(body),
      });
    } catch (error) {
      if (contribution) go(page + "?error=503");
      if (request) go(page + "?error=contribution-service");
      throw error;
    }
    if ((contribution || request || ["attach-reply", "close-with-reply", "dispatch", "close", "archive"].includes(command)) && response.status === 401) {
      login(page);
    }
    if (command === "close-with-reply" && response.status === 409) {
      go(page + "?error=closing-reply");
    }
    if (command === "attach-reply" && response.status === 404) {
      go(page + "?error=reply");
    }
    if (operation === "assign-copy" && response.ok) go(page + "?ok=copie");
    if (command === "reassign" && response.ok) go(page + "?ok=reaffectation");
    if (contribution && response.ok) go("/bannettes?contribution=transmise");
    if (outgoing && response.ok && command === "close") {
      go(`/sortant?ouvrir=1&courrier=${encodeURIComponent(id)}&ok=cloture`);
    }
    if (outgoing && response.ok && command === "archive") {
      go(`/bannettes?depart_archive=${encodeURIComponent(id)}`);
    }
    if (request) {
      if (response.ok) go(page + "?ok=contribution");
      if (response.status === 400) go(page + "?error=contribution-unit");
      if (response.status === 409) go(page + "?error=contribution-state");
      if (response.status === 422) go(page + "?error=contribution-fields");
      if (response.status !== 403) go(page + "?error=contribution-service");
    }
    go(page + "?" + signatureQuery + (response.ok ? "ok=1" : "error=" + response.status));
  }
  return <form className="entry-form" action={run}>{children}<button className="primary-button dark">{label}</button></form>;
}

const arabicErrors: Record<string, string> = {
  motif: "أدخل سببًا صالحًا.",
  "contribution-fields": "اختر وحدة وأدخل الطلب، في حدود 10,000 حرف.",
  "contribution-date": "أدخل تاريخ استحقاق صالحًا.",
  "contribution-unit": "الوحدة المساهمة غير متاحة. اختر وحدة نشطة.",
  "contribution-state": "تغيّرت حالة المراسلة. تحقق منها قبل إعادة الطلب.",
  "contribution-service": "تعذر تسجيل طلب المساهمة. يمكنك المحاولة مجددًا.",
  proof: "أدخل مرجع إثبات الإرسال.",
  "closing-reply": "حدّث التفاصيل وتأكد من إرسال الرد المرتبط.",
  reply: "لا يوجد رد مسجّل متاح بهذا الرقم.",
  "403": "لا يسمح دورك أو وحدتك بهذا الإجراء.",
  "409": "تحقق من حالة المراسلة والوثيقة المطلوبة.",
};
const arabicSuccess: Record<string, string> = {
  copie: "أُرسلت نسخة. عيّن الآن مسؤولًا لاتخاذ الإجراء.",
  reaffectation: "أُعيد إسناد المراسلة. يمكن للمستلم الجديد تولّي معالجتها.",
  contribution: "أُرسل طلب المساهمة.",
  cloture: "أُغلقت المراسلة الصادرة. يمكنك أرشفتها الآن.",
  reponse: "أُنشئ مشروع الرد ورُبط بالمراسلة الواردة.",
  suivi: "سُجّلت مراسلة جديدة ورُبطت بالملف المغلق.",
};

export function WorkflowNotice({error,ok,locale="fr"}: {error?:string; ok?:string; locale?: "fr" | "ar"}) {
  if (locale === "ar") {
    if (error) return <p role="alert">{arabicErrors[error] ?? "تعذر تنفيذ الطلب. تحقق من الحقول والوثيقة المرفقة."}</p>;
    return ok ? <p role="status">{arabicSuccess[ok] ?? "سُجّل الإجراء."}</p> : null;
  }
  if (error === "motif") return <p role="alert">Saisissez un motif valable.</p>;
  if (ok === "copie") return <p role="status">Copie transmise. Désignez maintenant un responsable pour action.</p>;
  if (ok === "reaffectation") return <p role="status">Courrier réaffecté. Le nouveau destinataire peut le prendre en charge.</p>;
  if (error === "contribution-fields") return <p role="alert">Choisissez une unité et saisissez la demande (10 000 caractères au plus).</p>;
  if (error === "contribution-date") return <p role="alert">Saisissez une date d’échéance valide.</p>;
  if (error === "contribution-unit") return <p role="alert">Cette unité contributrice est indisponible. Choisissez une unité active.</p>;
  if (error === "contribution-state") return <p role="alert">Le courrier a changé. Vérifiez son état avant de renouveler la demande.</p>;
  if (error === "contribution-service") return <p role="alert">La demande n’a pas pu être enregistrée. Vous pouvez réessayer.</p>;
  if (error === "proof") return <p role="alert">Saisissez la référence du justificatif d’expédition.</p>;
  if (error === "closing-reply") return <p role="alert">Actualisez la fiche et vérifiez que la réponse rattachée est expédiée.</p>;
  if (error === "reply") return <p role="alert">Aucune réponse enregistrée accessible avec ce numéro.</p>;
  if (error) return <p role="alert">{error === "403" ? "Votre rôle ou votre structure ne permet pas cette action." : error === "409" ? "Vérifiez l’état du courrier et la pièce requise." : "La demande a échoué. Vérifiez les champs et la pièce jointe."}</p>;
  return ok ? <p role="status">{ok === "contribution" ? "Demande de contribution transmise."
    : ok === "cloture" ? "Courrier départ clôturé. Vous pouvez maintenant l’archiver."
    : ok === "reponse" ? "Projet de réponse créé et rattaché au courrier entrant."
    : ok === "suivi" ? "Nouveau courrier enregistré et lié au dossier clôturé."
    : "Action enregistrée."}</p> : null;
}
