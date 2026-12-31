import type { Notification } from "./api";
import type { UiLocale } from "./locale-url";

type Translation = { title: string; message: string; language: UiLocale };
type Rule = { kind: string; title: string; pattern: RegExp; arabicTitle: string; arabicMessage: (reference: string) => string };

const rules: Rule[] = [
  { kind: "ASSIGNMENT", title: "Nouveau courrier affecté", pattern: /^Le courrier (.+) vous a été affecté\.$/, arabicTitle: "مراسلة جديدة مُسندة", arabicMessage: (reference) => `أُسندت إليك المراسلة ${reference}.` },
  { kind: "REASSIGNMENT", title: "Nouveau courrier affecté", pattern: /^Le courrier (.+) vous a été affecté\.$/, arabicTitle: "مراسلة جديدة مُسندة", arabicMessage: (reference) => `أُسندت إليك المراسلة ${reference}.` },
  { kind: "REASSIGNMENT", title: "Courrier réaffecté", pattern: /^Le courrier (.+) vous a été affecté\.$/, arabicTitle: "إعادة إسناد مراسلة", arabicMessage: (reference) => `أُعيد إسناد المراسلة ${reference} إليك.` },
  { kind: "REASSIGNMENT", title: "Copie de courrier reçue", pattern: /^Une copie du courrier (.+) vous a été transmise\.$/, arabicTitle: "استلام نسخة من مراسلة", arabicMessage: (reference) => `أُرسلت إليك نسخة من المراسلة ${reference}.` },
  { kind: "ASSIGNMENT_ENDED", title: "Affectation terminée", pattern: /^Un courrier précédemment affecté a été réorienté hors de votre bannette\.$/, arabicTitle: "انتهاء التكليف", arabicMessage: () => "أُعيد توجيه مراسلة كانت مسندة إليك خارج سلتك." },
  { kind: "CONTRIBUTION_REQUEST", title: "Contribution demandée", pattern: /^Une contribution est demandée pour le courrier (.+)\.$/, arabicTitle: "طلب مساهمة", arabicMessage: (reference) => `طُلبت مساهمة بشأن المراسلة ${reference}.` },
  { kind: "CONTRIBUTION_COMPLETED", title: "Contribution reçue", pattern: /^Une contribution au courrier (.+) a été transmise\.$/, arabicTitle: "استلام مساهمة", arabicMessage: (reference) => `أُرسلت مساهمة بشأن المراسلة ${reference}.` },
  { kind: "APPROVAL_REQUEST", title: "Validation demandée", pattern: /^Le courrier (.+) attend votre validation\.$/, arabicTitle: "طلب اعتماد", arabicMessage: (reference) => `المراسلة ${reference} بانتظار اعتمادك.` },
  { kind: "RETURNED_FOR_CORRECTION", title: "Courrier retourné pour correction", pattern: /^Le courrier (.+) doit être corrigé\.$/, arabicTitle: "إرجاع مراسلة للتصحيح", arabicMessage: (reference) => `تحتاج المراسلة ${reference} إلى تصحيح.` },
  { kind: "SIGNATURE_REQUEST", title: "Signature demandée", pattern: /^Le courrier (.+) attend votre signature\.$/, arabicTitle: "طلب توقيع", arabicMessage: (reference) => `المراسلة ${reference} بانتظار توقيعك.` },
  { kind: "READY_TO_DISPATCH", title: "Courrier à expédier", pattern: /^Le courrier (.+) est prêt à être expédié\.$/, arabicTitle: "مراسلة جاهزة للإرسال", arabicMessage: (reference) => `المراسلة ${reference} جاهزة للإرسال.` },
  { kind: "DISPATCH", title: "Courrier expédié", pattern: /^Le courrier (.+) a été expédié\.$/, arabicTitle: "إرسال مراسلة", arabicMessage: (reference) => `أُرسلت المراسلة ${reference}.` },
  { kind: "DUE_SOON", title: "Échéance proche", pattern: /^Le courrier (.+) arrive à échéance dans les 24 heures\.$/, arabicTitle: "اقتراب الأجل", arabicMessage: (reference) => `يحل أجل المراسلة ${reference} خلال 24 ساعة.` },
  { kind: "OVERDUE", title: "Échéance dépassée", pattern: /^Le courrier (.+) a dépassé son échéance\.$/, arabicTitle: "تجاوز الأجل", arabicMessage: (reference) => `تجاوزت المراسلة ${reference} أجلها.` },
  { kind: "DEMO_APPROVAL", title: "Courrier à valider", pattern: /^Le courrier (.+) attend une validation\.$/, arabicTitle: "مراسلة بانتظار الاعتماد", arabicMessage: (reference) => `المراسلة ${reference} بانتظار الاعتماد.` },
  { kind: "DEMO_ASSIGNMENT", title: "Courrier à examiner", pattern: /^Le courrier (.+) attend une orientation\.$/, arabicTitle: "مراسلة بانتظار التوجيه", arabicMessage: (reference) => `المراسلة ${reference} بانتظار التوجيه.` },
];

export function notificationContent(item: Pick<Notification, "notification_type" | "title" | "message">, locale: UiLocale): Translation {
  const original = { title: item.title, message: item.message, language: "fr" as const };
  if (locale !== "ar") return original;
  for (const rule of rules) {
    if (rule.kind !== item.notification_type || rule.title !== item.title) continue;
    const match = rule.pattern.exec(item.message);
    if (match) return { title: rule.arabicTitle, message: rule.arabicMessage(match[1] ?? ""), language: "ar" };
  }
  return original;
}
