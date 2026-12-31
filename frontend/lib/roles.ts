export const mailOfficeLabel = "Bureau du courrier";

const arabicRoles: Record<string, string> = {
  FUNCTIONAL_ADMIN: "مسؤول وظيفي", SYSTEM_ADMIN: "مسؤول تقني", MAIL_OFFICE: "مكتب البريد",
  ROUTING_AUTHORITY: "سلطة التوجيه", UNIT_MANAGER: "مسؤول وحدة", CASE_OFFICER: "موظف معالجة",
  APPROVER: "معتمِد", SIGNATORY: "موقّع", ARCHIVE_READER: "قارئ الأرشيف", AUDITOR: "مدقّق",
  CLEARANCE_RESTRICTED: "تصريح مقيّد", CLEARANCE_CONFIDENTIAL: "تصريح سري",
  CLEARANCE_HIGHLY_CONFIDENTIAL: "تصريح سري للغاية",
};

export function roleLabel(role: string, locale: "fr" | "ar" = "fr") {
  if (locale === "ar") return arabicRoles[role] ?? role;
  const labels: Record<string, string> = {
    MAIL_OFFICE: mailOfficeLabel,
    CLEARANCE_RESTRICTED: "Habilitation restreinte",
    CLEARANCE_CONFIDENTIAL: "Habilitation confidentielle",
    CLEARANCE_HIGHLY_CONFIDENTIAL: "Habilitation hautement confidentielle",
  };
  return labels[role] ?? role;
}
