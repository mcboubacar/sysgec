# Clôture de la qualification fonctionnelle locale — 30 décembre 2026

## Décision de périmètre

Le développement des fonctionnalités **retenues pour la version française locale** est clos sur la base des preuves techniques ci-dessous. Cette clôture ne vaut ni validation ergonomique par des utilisateurs humains, ni autorisation de mise en service institutionnelle. Aucun commit, publication ou déploiement institutionnel n’a été effectué.

Le maître d’ouvrage a confirmé : clôture motivée directe sans approbation supplémentaire ; échange après clôture enregistré comme nouveau courrier lié ; répertoire de contacts et écran des unités ; accès au courrier normal nominativement affecté réservé à l’agent nommé dans la vue d’entité ([ADR 0012](decisions/ADR-0012-visibilite-courriers-entite.md)). Les contributions interunités sensibles et l’interface arabe avec affichage de droite à gauche ont été reportées hors de cette version française. La mise en forme des exports est également reportée. Le chantier arabe a [commencé ensuite par un aperçu](version-arabe-2026-12-30.md).

## Fonctionnalités retenues et preuves

| Domaine | État local et preuve disponible |
| --- | --- |
| Courrier entrant, ventilation, traitement, clôture, scan et archive | Correctifs E1 à E6 [intégrés](integration-e1-e6-2026-12-26.md) ; 259 tests backend de ce jalon, contrôles PostgreSQL 16 ciblés et parcours Chromium isolés observés dans son rapport. |
| Courrier sortant, réponse, validation, signature, expédition et notifications | Circuits décrits dans le [plan](implementation-plan.md) et essais métier de la [recette sensible](recette-confidentialite-keycloak-2026-12-29.md) ; le circuit de réponse `RESTRICTED` y a été exercé sous Keycloak local. |
| Recherche par référence, objet, mots-clés et contenu OCR ; confidentialité et cloisonnement interunités | [Recette Keycloak de la recherche](recette-recherche-keycloak-2026-12-26.md), [jeu local de 29 courriers](recette-recherche-pilotes.md) et [recette des trois niveaux sensibles](recette-confidentialite-keycloak-2026-12-29.md). Les filtres et refus ont été contrôlés avant lecture des résultats. |
| Registres personnel et d’entité | [Recette métier définie](recette-registres-metier.md) et test ciblé `test_personal_registers.py` : le responsable ne lit ni ne voit dans la vue d’entité le dossier normal nominatif d’un collègue. Règle confirmée dans l’[ADR 0012](decisions/ADR-0012-visibilite-courriers-entite.md). |
| Relations entre courriers et suivi après clôture | [Relations bidirectionnelles protégées](relations-courriers-2026-12-28.md) ; un nouveau courrier fictif de suivi a été créé et lié à un courrier clôturé, sans changer l’état de celui-ci, dans la [qualification locale](qualification-referentiels-2026-12-30.md). |
| Référentiels des unités et contacts | Écrans, droits réels Keycloak, réutilisation d’un contact et refus d’accès vérifiés par trois parcours Chromium dans la [qualification locale](qualification-referentiels-2026-12-30.md). L’annuaire partagé ne reprend pas automatiquement les correspondants historiques. |
| Rapports, exports CSV/XLSX, tableau de bord, supervision et exploitation locale | Fonctions décrites dans le [plan](implementation-plan.md) et contrôles d’intégration consignés dans les [tests](testing.md). Leur disponibilité locale ne valide pas l’infrastructure institutionnelle. |

Le 30 décembre, après décision sur la vue d’entité, les **2 tests ciblés** de `test_personal_registers.py`, Ruff sur ce test et `git diff --check` ont réussi. Les trois tests Chromium Contacts/Unités/Suivi, le typecheck et le lint frontend ont réussi lors de l’étape précédente ; ils n’ont pas été rejoués pour la présente mise à jour de documentation et de test.

## Réserves avant mise en service

1. **Validation métier humaine** : les parcours pilotes et l’ergonomie des filtres, du répertoire et des courriers liés attendent un retour consigné. Les tests automatisés sous comptes pilotes ne représentent pas une séance utilisateur.
2. **Qualification institutionnelle** : environnement, domaine Keycloak, TLS, secrets, sauvegarde/restauration coordonnée, alertes, capacité et retour arrière restent à vérifier selon [Préparation production](production-readiness.md). Le dépôt local contient de nombreuses modifications non commitées ; la version candidate doit être figée et reproductible avant tout déploiement.
3. **Périmètre reporté** : interface arabe/RTL, contributions interunités des courriers sensibles, et mise en forme des exports. Aucun de ces reports n’ouvre de droit implicite.

## Améliorations priorisées après la clôture du développement retenu

La création guidée d’un nouvel entrant de suivi depuis une fiche clôturée a été [réalisée après cette clôture](decisions/ADR-0013-suivi-courrier-cloture.md). Elle crée le lien dans la transaction d’enregistrement ; les autres types d’association restent manuels.

| Priorité | Amélioration proposée | Condition de lancement et critère de fin |
| --- | --- | --- |
| P1, réalisé sur la pile locale | Actualiser immédiatement la liste des agents candidats après une révocation de rôle Keycloak. | La liste et les commandes nominatives vérifient le compte, le rôle et le niveau en direct ; voir [ADR-0014](decisions/ADR-0014-candidats-keycloak.md). La qualification sur une instance institutionnelle reste à faire. |
| P1 | Ajuster filtres, libellés et navigation selon les retours pilotes. | Décrire l’écart constaté, son rôle et son parcours ; accepter la correction après un nouvel essai du même parcours. |
| P2 | Améliorer la mise en forme des exports. | Report confirmé par le maître d’ouvrage ; définir d’abord un exemple attendu sans changer le contenu ni les droits. |
| P3, hors version retenue | Interface arabe/RTL et contributions interunités sensibles avec contributeur nommé. | Nécessitent un nouveau cadrage métier, une autorisation explicite et une qualification séparée. |

Les trois réserves de mise en service sont des **portes de validation**, distinctes de ce classement des améliorations. Un [gel source local](qualification-candidat-keycloak-2026-12-30.md) a été constitué et vérifié après l'essai réel de révocation Keycloak. Il reste à recueillir l'avis humain des pilotes sur la démo locale, puis à reconstruire et qualifier cette version sur l'environnement institutionnel. Modèle recommandé pour la préparation et le suivi : **2‑Sol medium**.
