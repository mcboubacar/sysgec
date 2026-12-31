# Qualification locale des référentiels et du suivi — 30 décembre 2026

## Périmètre

Pile locale `http://localhost:3000`, Keycloak et PostgreSQL existants. Les comptes de démonstration `test-mail-office`, `test-admin`, `test-officer`, `test-routing` et `pilot-a-low` ont été utilisés selon leurs rôles. Les sessions d’impersonation Keycloak destinées à Chromium étaient dans deux fichiers temporaires privés, supprimés après la recette. Aucun mot de passe ni jeton n’a été conservé dans le rapport.

Un contact explicitement partagé, **Contact de recette SYSGEC 2026-12-30** (`beceea18-2ff0-461a-993b-5ccf70975034`), a été créé puis modifié avec le bureau du courrier. Un nouveau courrier fictif `ARR-2026-000034` (`9e0b1aeb-b66b-403b-900d-2aaaafae3f8d`) a été enregistré puis lié par `FOLLOW_UP_TO` au courrier normal clôturé `ARR-WF-0001`. Ces deux données de recette restent visibles dans la pile locale pour démonstration ; aucun contact historique n’a été importé dans le répertoire. Aucune unité n’a été créée.

## Résultats observés

| Contrôle | Résultat |
| --- | --- |
| API avec vrais jetons Keycloak | `test-mail-office` et `test-officer` : répertoire 200 ; `test-routing` seul : 403 |
| Contact | Création 201, modification 200, lecture 200 par l’agent ; les correspondants des courriers historiques restent hors du répertoire |
| Nouveau courrier lié | Relation visible dans les deux sens ; état du dossier clôturé conservé |
| Chromium, bureau du courrier | Écran Contacts, modification, confirmation d’enregistrement et fiche du suivi lié : réussi |
| Chromium, administrateur fonctionnel | Écran des unités, formulaire de création d’unité et écran Contacts : réussi |
| Chromium, agent pilote | Recherche du contact, préremplissage du destinataire, absence d’action de gestion et refus de l’écran des unités : réussi |
| Traçabilité | Audit `DIRECTORY_CONTACT_CREATED`, `DIRECTORY_CONTACT_READ`, `DIRECTORY_CONTACT_UPDATED`, `DIRECTORY_LISTED` et `DIRECTORY_READ_DENIED` observé |

Les trois tests Chromium ciblés ont réussi. `npm --prefix frontend run typecheck`, `npm --prefix frontend run lint` et `git diff --check` ont réussi. La révision locale reste `0017_directory_contacts`. Après recette, PostgreSQL contient 44 courriers, 40 contacts historiques, 39 documents et 1 contact partagé ; la hausse d’un courrier et d’un contact historique correspond au suivi fictif créé par la recette.

## Limites et suite

La qualification est technique et locale. Un utilisateur pilote humain n’a pas encore donné d’avis sur l’ergonomie du répertoire. Le maître d’ouvrage a ensuite confirmé dans l’[ADR 0012](decisions/ADR-0012-visibilite-courriers-entite.md) que le responsable ne lit pas, par sa seule appartenance à l’unité, un courrier normal confié nominativement à un collègue ; les droits stricts actuels sont maintenus. La mise en service institutionnelle exige encore les contrôles de son environnement et la validation métier prévus dans le plan de déploiement.
