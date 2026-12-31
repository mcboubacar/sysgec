# ADR-0010 — Traitement des courriers sensibles par les unités

**Statut : accepté par le maître d’ouvrage ; qualification en cours.**

## Contexte

Les quatre niveaux de confidentialité existaient en base, mais les agents et responsables d’unité ne pouvaient traiter que `NORMAL`. La ventilation acceptait une affectation nominative dans l’API sans la proposer dans l’interface, et les réponses sortantes ne reprenaient pas le niveau de l’arrivée liée.

## Décision validée

- Trois habilitations de niveau sont gérées par Keycloak : `CLEARANCE_RESTRICTED`, `CLEARANCE_CONFIDENTIAL` et `CLEARANCE_HIGHLY_CONFIDENTIAL`. Le niveau supérieur couvre les niveaux inférieurs. La vérification croise le jeton signé et les rôles effectifs Keycloak à chaque requête.
- Un agent ou responsable d’unité cumule rôle métier, unité de l’affectation, habilitation de niveau et affectation nominative active. Une affectation collective ne donne aucun accès sensible.
- Le filtrage est commun à la fiche, la recherche métadonnées/OCR, les mots-clés, liens, pièces, tâches, notifications et rapports, avant pagination et extraction du contenu. Le lien entre courriers ne transfère aucun droit.
- La ventilation exige un agent cible nominatif possédant un rôle de traitement et le niveau nécessaire dans son unité. Le backend revérifie ce choix à la transaction.
- Une réponse hérite au minimum du niveau de l’arrivée liée ; plusieurs arrivées imposent le niveau le plus élevé. Le circuit sortant revérifie le niveau de chaque intervenant.
- Les refus et changements d’affectation sont audités sans contenu sensible.

Le bureau du courrier, la ventilation, l’approbation, la signature et la lecture des archives exigent aussi l’habilitation du niveau correspondant. Les agents d’unité ont en plus besoin d’une affectation nominative active. Les contributions interunités sensibles restent fermées tant que le contributeur ne peut pas être désigné nominativement. Aucun déclassement de niveau n’est offert.

Les rôles ne sont attribués à aucun compte automatiquement. Une révocation Keycloak bloque l’accès de l’agent dès la prochaine requête ; la liste des candidats à la ventilation, issue des scopes locaux synchronisés à la connexion, peut encore afficher son nom jusqu’à sa reconnexion, mais ne permet plus à cet agent de lire le courrier.

## Mise en œuvre et qualification

1. Catalogue Keycloak, migration additive et prédicat de niveau commun ajoutés, sans attribution automatique.
2. Sélection nominative et contrôle transactionnel ajoutés à la ventilation ; le niveau des réponses est hérité.
3. Qualification SQLite, PostgreSQL jetable et Keycloak isolé à terminer avant activation locale.

## Point de reprise

Les sources, migrations et données actuelles sont conservées. La mise en œuvre sera préparée et testée sur une base jetable avant toute migration de la pile principale. Une sauvegarde PostgreSQL et un contrôle des volumes accompagneront l'activation locale.
