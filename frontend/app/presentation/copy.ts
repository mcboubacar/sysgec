import type { UiLocale } from "../../lib/locale-url";

export const presentationCopy = {
  fr: {
    title: "Donnez à chaque courrier un parcours clair",
    category: "Gestion électronique du courrier",
    lead: "Avec SYSGEC, vos équipes savent qui traite le courrier, quand répondre et où retrouver la décision.",
    skip: "Aller au contenu",
    top: "Retour en haut",
    brand: "SYSGEC, haut de page",
    nav: "Présentation de SYSGEC",
    challenges: "Vos enjeux",
    process: "Fonctionnement",
    demoNav: "Démonstration",
    language: "Langue de la page",
    login: "Se connecter",
    watch: "Voir la vidéo (1 min)",
    received: "Enregistré",
    routed: "Affecté",
    archived: "Archivé",
    problem: "Quand l’information se disperse, le suivi se complique",
    audience: "Choisissez votre type d’organisation",
    scenarios: [
      {
        name: "Administration publique",
        question: "« Qui doit confirmer la réunion avant vendredi ? »",
        story: "Lundi, le bureau du courrier enregistre une invitation. Jeudi, le secrétariat cherche encore le service chargé de répondre. La demande figure au registre, le projet de réponse circule par courriel et la date limite approche.",
      },
      {
        name: "Grande entreprise",
        question: "« Le siège a-t-il validé notre réponse au fournisseur ? »",
        story: "Un fournisseur attend une réponse vendredi. L’agence a transmis son projet au siège, mais deux versions circulent encore. Pour savoir laquelle a été validée, votre équipe doit reprendre tout le fil des échanges.",
      },
      {
        name: "PME",
        question: "« A-t-on déjà répondu à ce client ? »",
        story: "Un client rappelle au sujet de sa réclamation. La personne qui suit le dossier est absente. Vous retrouvez la lettre dans un classeur et un brouillon sur le serveur, mais aucune trace de l’envoi.",
      },
      {
        name: "Organisation internationale",
        question: "« Le bureau régional a-t-il reçu l’accord du siège ? »",
        story: "Une délégation attend la confirmation d’une réunion avant vendredi. Entre le bureau local, la coordination régionale et le siège, chaque équipe détient une partie des échanges. Qui peut confirmer la décision au partenaire ?",
      },
    ],
    stepsTitle: "De la réception à l’archivage, en trois étapes",
    steps: [
      ["Enregistrez la demande", "Joignez le courrier reçu à sa fiche. Sa référence permet de retrouver le dossier et ses pièces."],
      ["Confiez le traitement", "Désignez la personne habilitée et fixez l’échéance. Elle prépare la réponse et la soumet pour validation."],
      ["Retrouvez la réponse", "Une fois l’expédition consignée, clôturez le dossier et archivez les courriers. Leur historique reste accessible aux personnes autorisées."],
    ],
    contactTitle: "Découvrez SYSGEC dans votre contexte",
    contactText: "Choisissez un courrier que vos équipes traitent souvent. Nous vous montrerons comment suivre son parcours, de sa réception à la réponse envoyée.",
    demo: {
      request: "Demander une démonstration",
      subject: "Demande de démonstration de SYSGEC",
      template: `Bonjour,

Je souhaite découvrir SYSGEC pour [organisation]. Nous aimerions voir comment suivre [type de courrier], de sa réception à son archivage.

Seriez-vous disponible [créneaux proposés] pour une démonstration ?

Bien cordialement,
[Nom et fonction]
[Coordonnées]`,
      close: "Fermer",
      instructions: "Complétez le brouillon, puis ajoutez le destinataire dans votre messagerie avant l’envoi.",
      message: "Votre message",
      open: "Ouvrir ma messagerie",
      copy: "Copier le brouillon",
      copied: "Objet et message copiés.",
      copyError: "Sélectionnez le texte et copiez-le manuellement.",
    },
    filmTitle: "Qui confirme la réunion ?",
    filmDownload: "Télécharger la vidéo",
    description: "Suivez vos courriers entrants et sortants de la réception à l’archivage. Découvrez le parcours d’une demande et de sa réponse dans SYSGEC.",
  },
  ar: {
    title: "امنحوا كل مراسلة مسارًا واضحًا",
    category: "إدارة المراسلات إلكترونيًا",
    lead: "مع SYSGEC، تعرف فرقكم من يتولى معالجة كل مراسلة، ومتى يجب الردّ، وأين تجد القرار المتخذ.",
    skip: "انتقلوا إلى المحتوى",
    top: "العودة إلى أعلى الصفحة",
    brand: "SYSGEC، أعلى الصفحة",
    nav: "التعريف بنظام SYSGEC",
    challenges: "تحدياتكم",
    process: "كيف يعمل",
    demoNav: "عرض توضيحي",
    language: "لغة الصفحة",
    login: "تسجيل الدخول",
    watch: "شاهدوا الفيديو (دقيقة واحدة)",
    received: "تم التسجيل",
    routed: "تم الإسناد",
    archived: "تمت الأرشفة",
    problem: "حين تتوزّع المعلومات، تصعب المتابعة",
    audience: "اختاروا نوع مؤسستكم",
    scenarios: [
      {
        name: "إدارة عمومية",
        question: "«من عليه تأكيد المشاركة في الاجتماع قبل الجمعة؟»",
        story: "يوم الاثنين، يسجّل مكتب المراسلات دعوةً للاجتماع. وفي يوم الخميس، لا تزال الأمانة تبحث عن الجهة المكلّفة بالرد. الطلب مقيّد في السجلّ، ومسودّة الردّ متداولة بالبريد الإلكتروني، والموعد النهائي يقترب.",
      },
      {
        name: "شركة كبيرة",
        question: "«هل اعتمد المقرّ الرئيسي ردّنا على المورّد؟»",
        story: "ينتظر المورّد ردًا يوم الجمعة. أرسل الفرع مسودّته إلى المقرّ الرئيسي، لكن نسختين لا تزالان متداولتين. لمعرفة أيّهما اعتُمدت، يضطرّ فريقكم إلى مراجعة جميع الرسائل المتبادلة.",
      },
      {
        name: "مؤسسة صغيرة أو متوسطة",
        question: "«هل رددنا على هذا العميل؟»",
        story: "يتّصل عميل للاستفسار عن شكواه، والمسؤول عن الملفّ غائب. تجدون الخطاب في حافظة ورقية ومسودّة على الخادم، لكن لا أثر لإرسال الردّ.",
      },
      {
        name: "منظمة دولية",
        question: "«هل تلقّى المكتب الإقليمي موافقة المقرّ الرئيسي؟»",
        story: "ينتظر وفد تأكيد موعد الاجتماع قبل الجمعة. لدى المكتب المحلّي والتنسيق الإقليمي والمقرّ الرئيسي أجزاء متفرّقة من المراسلات. فمن يستطيع إبلاغ الشريك بالقرار؟",
      },
    ],
    stepsTitle: "من الاستلام إلى الأرشفة في ثلاث خطوات",
    steps: [
      ["سجّلوا الطلب", "أرفقوا المراسلة الواردة بسجلّها. يتيح الرقم المرجعي الرجوع إلى الملفّ ومرفقاته."],
      ["أسندوا المعالجة", "حدّدوا المسؤول المخوّل بالمعالجة والموعد النهائي. يُعدّ المسؤول الردّ ويرفعه للاعتماد."],
      ["اعثروا على الردّ", "بعد توثيق الإرسال، أغلقوا الملفّ وأرشفوا المراسلات. يظلّ سجلّ الإجراءات متاحًا للمخوّلين بالاطّلاع."],
    ],
    contactTitle: "تعرّفوا على SYSGEC من خلال مثال من مؤسستكم",
    contactText: "اختاروا نوعًا من المراسلات التي تعالجها فرقكم بانتظام. سنعرض لكم كيفية متابعتها من الاستلام إلى إرسال الردّ.",
    demo: {
      request: "اطلبوا عرضًا توضيحيًا",
      subject: "طلب عرض توضيحي لنظام SYSGEC",
      template: `مرحبًا،

أودّ التعرّف على نظام SYSGEC لاستخدامه في [اسم المؤسسة]. نرغب في معرفة كيفية متابعة [نوع المراسلة] من الاستلام إلى الأرشفة.

هل تناسبكم [المواعيد المقترحة] لتقديم عرض توضيحي؟

مع التحية،
[الاسم والوظيفة]
[بيانات الاتصال]`,
      close: "إغلاق",
      instructions: "أكملوا المسودّة وأضيفوا عنوان المستلِم في تطبيق البريد قبل الإرسال.",
      message: "رسالتكم",
      open: "فتح تطبيق البريد",
      copy: "نسخ المسودّة",
      copied: "تم نسخ عنوان الرسالة ونصّها.",
      copyError: "حدّدوا النصّ وانسخوه يدويًا.",
    },
    filmTitle: "مَن يؤكّد المشاركة في الاجتماع؟",
    filmDownload: "تنزيل الفيديو",
    description: "تابعوا المراسلات الواردة والصادرة من الاستلام إلى الأرشفة، وتعرّفوا على مسار الطلب والردّ عليه في نظام SYSGEC.",
  },
};

export type PresentationCopy = (typeof presentationCopy)[UiLocale];
