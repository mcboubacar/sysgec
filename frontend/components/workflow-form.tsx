import type { ReactNode } from "react";
import { redirect } from "next/navigation";
import { getAccessToken } from "../lib/session";

type Command = "assign" | "start" | "close-without-reply" | "prepare-reply" | "submit-routing" |
  "archive" | "close" | "attach-reply" | "close-with-reply" | "dispatch" | "versions" | "submit" | "approve" | "reject" | "request-signature" | "sign" | "register";

export function WorkflowForm({ id, version, command, outgoing, label, children }: {
  id: string; version: number; command: Command; outgoing?: boolean; label: string; children?: ReactNode;
}) {
  async function run(data: FormData) {
    "use server";
    const token = await getAccessToken();
    const page = outgoing ? "/sortant" : "/registre/" + id;
    if (!token) redirect("/connexion");
    const base = (process.env.SYSGEC_INTERNAL_API_URL ?? "http://backend:8000") + "/api/v1/";
    const headers = { Authorization: "Bearer " + token };
    const body: Record<string, unknown> = {expected_row_version: version};
    for (const key of ["organizational_unit_id", "purpose", "reason", "content_text", "comment", "official_number", "proof_reference", "retention_rule"]) {
      if (data.has(key)) body[key] = data.get(key);
    }
    if (command === "dispatch") {
      const proof = data.get("proof_reference");
      if (typeof proof !== "string" || !proof.trim()) redirect(page + "?error=proof");
      body.proof_reference = proof.trim();
      body.dispatched_at = new Date().toISOString();
    }
    if (command === "sign") {
      const upload = new FormData();
      const file = data.get("file");
      if (!(file instanceof File) || !file.size) redirect(page + "?error=piece");
      upload.set("file", file);
      const res = await fetch(base + "correspondences/" + id + "/documents", {method:"POST", headers, body:upload});
      if (!res.ok) redirect(page + "?error=piece");
      body.document_id = (await res.json()).id;
    }
    const response = await fetch(base + (outgoing && command !== "archive" ? "outgoing/" : "correspondences/") + id + "/" + command, {
      method:"POST", headers:{...headers, "Content-Type":"application/json"}, body:JSON.stringify(body),
    });
    if (["attach-reply", "close-with-reply", "dispatch", "close", "archive"].includes(command) && response.status === 401) {
      redirect("/api/auth/login?returnTo=" + encodeURIComponent(page));
    }
    if (command === "close-with-reply" && response.status === 409) {
      redirect(page + "?error=closing-reply");
    }
    if (command === "attach-reply" && response.status === 404) {
      redirect(page + "?error=reply");
    }
    redirect(page + (response.ok ? "?ok=1" : "?error=" + response.status));
  }
  return <form className="entry-form" action={run}>{children}<button className="primary-button dark">{label}</button></form>;
}

export function WorkflowNotice({error,ok}: {error?:string; ok?:string}) {
  if (error === "proof") return <p role="alert">Saisissez la référence du justificatif d’expédition.</p>;
  if (error === "closing-reply") return <p role="alert">Actualisez la fiche et vérifiez que la réponse rattachée est expédiée.</p>;
  if (error === "reply") return <p role="alert">Aucune réponse enregistrée accessible avec ce numéro.</p>;
  if (error) return <p role="alert">{error === "403" ? "Votre rôle ou votre structure ne permet pas cette action." : error === "409" ? "Vérifiez l’état du courrier et la pièce requise." : "La demande a échoué. Vérifiez les champs et la pièce jointe."}</p>;
  return ok ? <p role="status">Action enregistrée.</p> : null;
}
