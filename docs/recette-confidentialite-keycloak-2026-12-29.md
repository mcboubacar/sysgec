# Recette locale de confidentialité sous Keycloak — 29 décembre 2026

## Périmètre et identités

La recette a utilisé la pile locale SYSGEC, ses unités existantes et de vrais jetons OIDC délivrés par Keycloak. Les comptes de démonstration `test-mail-office`, `test-routing`, `test-officer`, `test-approver` et `test-signatory` ont reçu `CLEARANCE_HIGHLY_CONFIDENTIAL`, ce qui couvre les trois niveaux sensibles. Leurs rôles antérieurs ont été conservés dans `backups/confidentiality-20261229T001500Z/demo-clearances-before.json`. Aucun mot de passe n’a été lu, modifié ou affiché ; la connexion de recette a utilisé l’impersonation administrative de ces seuls comptes locaux.

Un agent de recette interunité de niveau `RESTRICTED` a été créé dans la DG, puis désactivé après les contrôles. Deux lecteurs d’archives temporaires dans la DAF, aux niveaux `RESTRICTED` et `HIGHLY_CONFIDENTIAL`, ont également été désactivés. Les anciens profils `test-manager` et `test-archive` n’étaient pas présents dans le Keycloak local ; la recette n’a pas modifié leurs lignes PostgreSQL.

## Résultats réellement observés

| Contrôle | Résultat |
| --- | --- |
| Session OIDC réelle de l’agent DAF | `/me` : 200, `CASE_OFFICER` et `CLEARANCE_HIGHLY_CONFIDENTIAL` effectifs |
| Trois niveaux sensibles | Courriers enregistrés, scan PDF validé par ClamAV, routage et affectation nominative à l’agent DAF |
| Affectation collective | Refus 422 aux trois niveaux |
| Candidats à la ventilation | Agent DAF habilité présent ; agent DG de niveau `RESTRICTED` proposé seulement pour `RESTRICTED` |
| Cloisonnement interunités | Fiches refusées à l’agent DG malgré son rôle et son habilitation ; recherches par mot-clé sans résultat pour lui |
| Recherche par mot-clé | Chaque courrier retrouvé par son agent affecté |
| Recherche dans le texte PDF indexé | Les trois termes documentaires retrouvés après OCR, dans les trois niveaux |
| Circuit de réponse `RESTRICTED` | Niveau hérité ; rédaction, approbation, signature manuscrite PDF, enregistrement officiel, expédition, clôtures départ et arrivée réussis |
| Courriers `CONFIDENTIAL` et `HIGHLY_CONFIDENTIAL` | Prise en charge et classement motivé réussis |
| Archives | Cinq courriers sensibles archivés ; lecteur DAF au plus haut niveau : les cinq accessibles et PDF lisible ; lecteur `RESTRICTED` : les trois dossiers restreints accessibles et accès au niveau supérieur refusé |
| Interface Chromium sous Keycloak | Deux tests réussis : fiche, recherche par mot-clé, extrait OCR et refus de la rubrique au compte auditeur |
| Audit | Trois `ASSIGNMENT_DENIED` et onze `INCOMING_READ_DENIED` observés dans PostgreSQL après la recette |

Le rapport machine local est `backups/recette-sensitive-20261229003406.json`, accessible seulement au propriétaire. Il contient les identifiants des dossiers de recette, leurs références et les termes synthétiques, sans jeton ni mot de passe. Le premier essai avait créé un courrier `RESTRICTED` resté en ventilation à cause d’une version de formulaire périmée dans le script de contrôle ; il a ensuite été affecté, classé sans réponse et archivé par les commandes métier. La base contient quatorze courriers après la recette, contre neuf avant l’étape.

## Limites restantes

Cette recette porte sur le domaine et les données de démonstration locaux. Les cinq habilitations de plus haut niveau restent attribuées aux comptes `test-*` de cette pile pour permettre une démonstration ; elles ne constituent pas une attribution institutionnelle. Les comptes temporaires sans mot de passe sont désactivés. La validation d’ergonomie par des utilisateurs pilotes sur une instance de recette dédiée reste à conduire lorsque leurs identités et l’instance seront fournies. Les contributions interunités sensibles restent fermées tant qu’une affectation nominative du contributeur n’est pas développée.

## Reprise

Les contrôles API sont reproductibles par `backend/.venv/bin/python scripts/recette-sensitive-keycloak.py`, qui crée de nouveaux courriers de démonstration. Le contrôle Chromium ciblé se lance avec `SYSGEC_SENSITIVE_RECIPE_REPORT` pointant vers le rapport machine, `PLAYWRIGHT_BASE_URL=http://localhost:3000` et `npx playwright test tests/e2e/sensitive-keycloak.spec.ts --project=chromium --workers=1` depuis `frontend/`. Ces commandes sont réservées à la pile locale ; ne pas les lancer sur une instance institutionnelle.
