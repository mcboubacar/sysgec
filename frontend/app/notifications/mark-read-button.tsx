"use client";

import { useFormStatus } from "react-dom";

export function MarkReadButton({ descriptionId, locale = "fr" }: { descriptionId: string; locale?: "fr" | "ar" }) {
  const { pending } = useFormStatus();
  return (
    <button className="secondary-button" type="submit" aria-describedby={descriptionId} disabled={pending}>
      {pending ? locale === "ar" ? "جارٍ الحفظ…" : "Enregistrement…" : locale === "ar" ? "تعليم كمقروء" : "Marquer comme lue"}
    </button>
  );
}
