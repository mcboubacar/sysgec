# ADR-0011 — Réaffectation d’un courrier entrant

**Statut : implémenté sur la pile locale ; validation métier à venir.**

## Contexte

La ventilation initiale crée une affectation responsable. Un courrier déjà affecté ne disposait pas d’une commande de transfert ordinaire ; la réparation d’une ancienne affectation « pour information » ne couvre pas ce cas.

## Décision

- Seule l’autorité de ventilation peut réaffecter un courrier `ASSIGNED` ou `IN_PROGRESS` non archivé. Le transfert remet le courrier à `ASSIGNED`. Une contribution ou une réponse déjà engagée doit suivre son propre circuit avant tout nouveau transfert.
- La version attendue, le périmètre hiérarchique de l’ancienne et de la nouvelle unité, le niveau de confidentialité et l’existence d’un unique responsable actif pour action sont contrôlés dans la transaction.
- L’ancienne affectation passe à `ENDED`, avec sa date de fin. La nouvelle affectation pour action est créée ; l’échéance existante est conservée sauf remplacement explicite. Les copies ne sont pas transformées en responsabilité.
- Pour un courrier sensible, le destinataire doit être nominatif et habilité au niveau correspondant dans son unité. Un destinataire nominatif de niveau normal doit aussi être actif et posséder un rôle de traitement dans son unité.
- L’événement `REASSIGNED` indique la nouvelle destination. Le journal d’audit conserve les identifiants des deux affectations, sans texte libre. Le nouveau destinataire reçoit une notification liée au courrier ; l’ancien reçoit un avis sans référence ni lien, car ses droits de lecture peuvent avoir cessé.

Cette commande réutilise les tables et événements existants ; aucune migration n’est nécessaire.
