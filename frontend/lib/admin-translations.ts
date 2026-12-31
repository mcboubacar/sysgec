export const profileTranslations = {
  fr: { back: "Tableau de bord", eyebrow: "Compte", title: "Mon profil", intro: "Vos informations et vos habilitations dans SYSGEC.", login: "Connectez-vous pour voir votre profil", loginMessage: "Votre profil est fourni par l’identité institutionnelle.", loginButton: "Se connecter", unavailable: "Le profil est indisponible", identity: "Identité", name: "Nom", email: "Adresse électronique", identifier: "Identifiant", roles: "Rôles", logout: "Se déconnecter et changer de compte" },
  ar: { back: "لوحة القيادة", eyebrow: "الحساب", title: "ملفي الشخصي", intro: "بياناتك وصلاحياتك في SYSGEC.", login: "سجّل الدخول لعرض ملفك الشخصي", loginMessage: "تأتي بيانات ملفك من نظام الهوية المؤسسية.", loginButton: "تسجيل الدخول", unavailable: "الملف الشخصي غير متاح", identity: "الهوية", name: "الاسم", email: "البريد الإلكتروني", identifier: "المعرّف", roles: "الأدوار", logout: "تسجيل الخروج وتغيير الحساب" },
} as const;

export const administrationTranslations = {
  fr: { back: "Tableau de bord", eyebrow: "Gouvernance", title: "Administration", intro: "Les réglages fonctionnels de votre organisation.", units: "Entités et périmètres", unitsIntro: "Consultez et créez les unités de l’organisation.", contacts: "Contacts", contactsIntro: "Gérez le répertoire partagé des correspondants.", users: "Utilisateurs et rôles", usersIntro: "Ouvrez la console des identités ou déconnectez-vous.", permissions: "Rôles et accès", permissionsIntro: "Consultez les périmètres enregistrés et ouvrez la gestion des rôles Keycloak.", audit: "Journal d’audit", auditIntro: "Consultez les événements enregistrés." },
  ar: { back: "لوحة القيادة", eyebrow: "الحوكمة", title: "الإدارة", intro: "إعدادات العمل في مؤسستك.", units: "الوحدات والنطاقات", unitsIntro: "اطلع على وحدات المؤسسة وأنشئ وحدات جديدة.", contacts: "جهات الاتصال", contactsIntro: "أدِر الدليل المشترك للمراسلين.", users: "المستخدمون والأدوار", usersIntro: "افتح إدارة الهويات أو سجّل الخروج.", permissions: "الأدوار والصلاحيات", permissionsIntro: "اطلع على نطاقات الصلاحية وافتح إدارة الأدوار في Keycloak.", audit: "سجل التدقيق", auditIntro: "اطلع على الأحداث المسجلة." },
} as const;

export const administrationAccessTranslations = {
  fr: { denied: "Accès refusé", deniedMessage: "Votre compte ne dispose pas de l’habilitation requise.", login: "Connectez-vous pour continuer", loginMessage: "Cette rubrique nécessite une session SYSGEC.", loginButton: "Se connecter", pages: "Pages des résultats", previous: "Page précédente", page: "Page", next: "Page suivante" },
  ar: { denied: "رُفض الوصول", deniedMessage: "لا يملك حسابك الصلاحية المطلوبة.", login: "سجّل الدخول للمتابعة", loginMessage: "يتطلب هذا القسم جلسة SYSGEC.", loginButton: "تسجيل الدخول", pages: "صفحات النتائج", previous: "الصفحة السابقة", page: "صفحة", next: "الصفحة التالية" },
} as const;

export const keycloakLinkTranslations = {
  fr: { help: "La console réutilise votre session Keycloak lorsque les deux applications utilisent le même domaine. Elle vérifie vos droits de gestion à l’ouverture.", newTab: "nouvel onglet", return: "Pour revenir dans SYSGEC, fermez l’onglet Keycloak ou revenez à cet onglet." },
  ar: { help: "تستخدم لوحة Keycloak جلستك إذا كان التطبيقان على النطاق نفسه، وتتحقق من صلاحيات الإدارة عند فتحها.", newTab: "علامة تبويب جديدة", return: "للعودة إلى SYSGEC، أغلق علامة تبويب Keycloak أو ارجع إلى هذه العلامة." },
} as const;

export const unitsTranslations = {
  fr: { eyebrow: "Organisation", title: "Entités et périmètres", intro: "Consultez les unités actives et leurs rattachements.", back: "Administration", unavailable: "Les unités sont indisponibles.", created: "Unité créée.", denied: "La création d’une unité vous est refusée.", failed: "Impossible de créer l’unité. Vérifiez le code et le rattachement.", create: "Créer une unité", name: "Nom de l’unité", code: "Code", parent: "Unité parente", noParent: "Aucune (unité racine)", submit: "Créer l’unité", list: "Unités administratives", empty: "Aucune unité active.", shortName: "Nom", attachment: "Rattachement", level: "Niveau", root: "Racine" },
  ar: { eyebrow: "المؤسسة", title: "الوحدات والنطاقات", intro: "اطلع على الوحدات النشطة والجهات التي تتبع لها.", back: "الإدارة", unavailable: "الوحدات غير متاحة.", created: "أُنشئت الوحدة.", denied: "رُفض طلب إنشاء الوحدة.", failed: "تعذر إنشاء الوحدة. تحقق من الرمز والجهة التابعة لها.", create: "إنشاء وحدة", name: "اسم الوحدة", code: "الرمز", parent: "الوحدة الأم", noParent: "لا توجد (وحدة رئيسية)", submit: "إنشاء الوحدة", list: "الوحدات الإدارية", empty: "لا توجد وحدات نشطة.", shortName: "الاسم", attachment: "التبعية", level: "المستوى", root: "رئيسية" },
} as const;

export const usersTranslations = {
  fr: { eyebrow: "Comptes", title: "Utilisateurs et rôles", accessIntro: "Gérez les comptes SYSGEC.", intro: "Les identités sont créées dans Keycloak, puis leurs habilitations métier sont utilisées par SYSGEC.", back: "Retour au tableau de bord d’administration", identity: "Gestion des identités", edit: "Créer ou modifier un utilisateur", help: "Utilisez la console Keycloak institutionnelle pour créer un compte, réinitialiser son mot de passe et lui attribuer les rôles SYSGEC.", openUsers: "Ouvrir la gestion des utilisateurs dans Keycloak", logout: "Déconnexion", logoutHelp: "Déconnectez la session actuelle, puis choisissez un autre compte sur l’écran Keycloak.", logoutButton: "Se déconnecter", demo: "Comptes de démonstration locaux", demoTitle: "Profils de démonstration", identifier: "Identifiant", function: "Fonction", role: "Rôle", provisioning: "La procédure de provisionnement de ces profils figure dans scripts/README.md." },
  ar: { eyebrow: "الحسابات", title: "المستخدمون والأدوار", accessIntro: "إدارة حسابات SYSGEC.", intro: "تُنشأ الهويات في Keycloak وتستخدم SYSGEC صلاحياتها المهنية.", back: "العودة إلى لوحة الإدارة", identity: "إدارة الهويات", edit: "إنشاء مستخدم أو تعديله", help: "استخدم لوحة Keycloak المؤسسية لإنشاء حساب أو إعادة تعيين كلمة مروره أو منحه أدوار SYSGEC.", openUsers: "فتح إدارة المستخدمين في Keycloak", logout: "تسجيل الخروج", logoutHelp: "سجّل الخروج من الجلسة الحالية ثم اختر حسابًا آخر في شاشة Keycloak.", logoutButton: "تسجيل الخروج", demo: "حسابات العرض المحلية", demoTitle: "ملفات العرض", identifier: "المعرّف", function: "الوظيفة", role: "الدور", provisioning: "إجراءات تجهيز هذه الحسابات موضحة في scripts/README.md." },
} as const;

export const permissionsTranslations = {
  fr: { eyebrow: "Habilitations", title: "Rôles et accès", intro: "Consultez les périmètres enregistrés dans SYSGEC. Keycloak attribue les rôles de connexion.", back: "Retour au tableau de bord d’administration", heading: "Périmètres des comptes actifs", openRoles: "Administrer les rôles dans Keycloak", empty: "Aucun périmètre sur cette page.", user: "Utilisateur", role: "Rôle", unit: "Unité", global: "Global" },
  ar: { eyebrow: "الصلاحيات", title: "الأدوار والصلاحيات", intro: "اطلع على النطاقات المسجلة في SYSGEC. يمنح Keycloak أدوار تسجيل الدخول.", back: "العودة إلى لوحة الإدارة", heading: "نطاقات الحسابات النشطة", openRoles: "إدارة الأدوار في Keycloak", empty: "لا توجد نطاقات في هذه الصفحة.", user: "المستخدم", role: "الدور", unit: "الوحدة", global: "عام" },
} as const;

export const auditTranslations = {
  fr: { eyebrow: "Traçabilité", title: "Journal d’audit", intro: "Consultez les événements enregistrés, du plus récent au plus ancien.", back: "Administration", heading: "Événements enregistrés", empty: "Aucun événement sur cette page.", date: "Date", action: "Action", resource: "Type d’objet", author: "Identifiant de l’auteur" },
  ar: { eyebrow: "التتبع", title: "سجل التدقيق", intro: "اطلع على الأحداث المسجلة من الأحدث إلى الأقدم.", back: "الإدارة", heading: "الأحداث المسجلة", empty: "لا توجد أحداث في هذه الصفحة.", date: "التاريخ", action: "الإجراء", resource: "نوع العنصر", author: "معرّف المنفّذ" },
} as const;

export const arabicAuditActions: Record<string, string> = {
  AUTHENTICATED: "تسجيل الدخول", NOTIFICATIONS_LISTED: "عرض الإشعارات", DASHBOARD_VIEWED: "عرض لوحة القيادة",
  SEARCH_EXECUTED: "إجراء بحث", ORGANIZATIONAL_UNITS_READ: "عرض الوحدات", INCOMING_READ: "عرض مراسلة واردة",
  OUTGOING_LISTED: "عرض البريد الصادر", INCOMING_LISTED: "عرض البريد الوارد", KEYWORDS_READ: "عرض الكلمات المفتاحية",
  WORKFLOW_HISTORY_READ: "عرض التسلسل الزمني", LINKS_READ: "عرض المراسلات المرتبطة", ASSIGNEES_LISTED: "عرض المكلّفين",
  MY_TASKS_READ: "عرض مهامي", DOCUMENT_UPLOADED: "إيداع وثيقة", INCOMING_SCAN_ARCHIVED: "أرشفة المسح الضوئي الوارد",
  ASSIGNED: "إسناد مراسلة", INCOMING_REGISTERED: "تسجيل مراسلة واردة", SUBMITTED_FOR_ROUTING: "إحالة للتوجيه",
  DOCUMENT_LIST_READ: "عرض قائمة الوثائق", CONTRIBUTION_RESPONSES_DENIED: "رفض عرض ردود المساهمات",
  DOCUMENT_STATUS_READ: "عرض حالة الوثيقة", DOCUMENT_READ: "عرض وثيقة", ARCHIVE_LISTED: "عرض الأرشيف",
  DIRECTORY_LISTED: "عرض جهات الاتصال", INCOMING_READ_DENIED: "رفض عرض مراسلة واردة",
  REPORT_ACCESS_DENIED: "رفض عرض التقارير", ROLE_SCOPES_LISTED: "عرض نطاقات الأدوار",
  KEYWORDS_UPDATED: "تحديث الكلمات المفتاحية", MY_HISTORY_READ: "عرض سجل معالجاتي",
  LIST_ARCHIVE_DENIED: "رفض عرض الأرشيف",
};

export const arabicAuditResources: Record<string, string> = {
  correspondence: "مراسلة", user: "مستخدم", notification: "إشعار", dashboard: "لوحة القيادة",
  organizational_unit: "وحدة", document: "وثيقة", tasks: "مهام", directory_contact: "جهة اتصال",
  archive: "أرشيف", report: "تقرير", role_scope: "نطاق دور", audit_log: "سجل تدقيق",
  correspondence_link: "رابط مراسلات",
};
