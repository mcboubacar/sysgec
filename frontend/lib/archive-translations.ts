export const archiveTranslations = {
  fr: {
    back: "Tableau de bord", loginButton: "Se connecter", eyebrow: "Conservation", title: "Archives", intro: "Retrouvez les courriers clôturés et leurs règles de conservation.",
    added: "Scan ajouté aux archives.", invalidScan: "Sélectionnez le scan au format PDF.", quarantine: "Le scan est en quarantaine.", failed: "Le scan n’a pas pu être ajouté. Actualisez la fiche et vérifiez le PDF.",
    term: "Mot ou expression", placeholder: "Référence, objet ou texte du document", mode: "Champ recherché", all: "Fiche et documents", metadata: "Fiche uniquement", documents: "Documents uniquement", reference: "Référence", keyword: "Mot-clé associé", type: "Type", allTypes: "Tous", incoming: "Arrivé", outgoing: "Départ", unit: "Entité", allUnits: "Toutes les entités", myUnits: "Mes entités", search: "Rechercher", clear: "Effacer les critères",
    denied: "Accès aux archives refusé", deniedMessage: "Votre compte ne dispose pas des droits de consultation des archives.", login: "Connectez-vous pour ouvrir les archives", loginMessage: "L’accès est limité aux habilitations d’archives.", invalid: "Filtres invalides", invalidMessage: "Vérifiez le terme et l’entité sélectionnée.", unavailable: "Les archives sont indisponibles", empty: "Aucune archive", emptyMessage: "Modifiez les critères ou revenez à la page précédente.", results: "Dossiers archivés · page", correspondence: "Courrier", linked: "Courriers liés", archivedAt: "Archivé le", retention: "Conservation", location: "Emplacement", open: "Consulter le dossier", status: "État", closedReply: "Clôturé avec réponse", closedNoReply: "Classé sans réponse", closed: "Clôturé", download: "Télécharger le document final", noDocument: "Document final indisponible", finalScan: "Scan final (PDF)", addScan: "Ajouter le scan", digital: "Numérique", pages: "Pages des archives", previous: "Page précédente", page: "Page", next: "Page suivante", first: "Première page",
    preview: "Aperçu arabe des archives. Les autres écrans restent en français pendant leur traduction.",
  },
  ar: {
    back: "لوحة القيادة", loginButton: "تسجيل الدخول", eyebrow: "الحفظ", title: "الأرشيف", intro: "اطلع على المراسلات المغلقة وقواعد حفظها.",
    added: "أضيف المسح الضوئي إلى الأرشيف.", invalidScan: "اختر ملف المسح الضوئي بصيغة PDF.", quarantine: "المسح الضوئي قيد الحجر.", failed: "تعذرت إضافة المسح الضوئي. حدّث الصفحة وتحقق من ملف PDF.",
    term: "كلمة أو عبارة", placeholder: "المرجع أو الموضوع أو نص الوثيقة", mode: "نطاق البحث", all: "البيانات والوثائق", metadata: "البيانات فقط", documents: "الوثائق فقط", reference: "المرجع", keyword: "كلمة مفتاحية مرتبطة", type: "النوع", allTypes: "الكل", incoming: "وارد", outgoing: "صادر", unit: "الوحدة", allUnits: "كل الوحدات", myUnits: "وحداتي", search: "بحث", clear: "مسح المعايير",
    denied: "رُفض الوصول إلى الأرشيف", deniedMessage: "لا يملك حسابك صلاحية الاطلاع على الأرشيف.", login: "سجّل الدخول لفتح الأرشيف", loginMessage: "يقتصر الوصول على المخوّلين بالاطلاع على الأرشيف.", invalid: "عوامل تصفية غير صالحة", invalidMessage: "تحقق من كلمة البحث والوحدة المحددة.", unavailable: "الأرشيف غير متاح", empty: "لا توجد مراسلات مؤرشفة", emptyMessage: "عدّل المعايير أو ارجع إلى الصفحة السابقة.", results: "الملفات المؤرشفة · الصفحة", correspondence: "المراسلة", linked: "المراسلات المرتبطة", archivedAt: "تاريخ الأرشفة", retention: "مدة الحفظ", location: "الموقع", open: "عرض الملف", status: "الحالة", closedReply: "أُغلق مع رد", closedNoReply: "أُغلق دون رد", closed: "مغلق", download: "تنزيل الوثيقة النهائية", noDocument: "الوثيقة النهائية غير متاحة", finalScan: "المسح الضوئي النهائي (PDF)", addScan: "إضافة المسح الضوئي", digital: "رقمي", pages: "صفحات الأرشيف", previous: "الصفحة السابقة", page: "صفحة", next: "الصفحة التالية", first: "الصفحة الأولى",
    preview: "هذه معاينة للأرشيف بالعربية. تبقى الشاشات الأخرى بالفرنسية ريثما تُترجم.",
  },
} as const;

const arabicRetentionRules: Record<string, string> = {
  "Recette de confidentialité locale": "التحقق المحلي من السرية",
  "Démonstration locale": "عرض تجريبي محلي",
};

export function archiveRetentionContent(rule: string, locale: "fr" | "ar") {
  if (locale === "ar" && arabicRetentionRules[rule]) {
    return { text: arabicRetentionRules[rule], language: "ar" as const };
  }
  return { text: rule, language: "fr" as const };
}
