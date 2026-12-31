# ADR 0013 — Création guidée d’un courrier de suivi après clôture

**Statut : implémenté sur la pile locale.**

## Décision

Depuis la fiche d’un courrier entrant clôturé, le bureau du courrier peut ouvrir l’enregistrement d’un nouveau courrier complémentaire. La commande `POST /api/v1/incoming` accepte alors `follow_up_to_id`. Elle vérifie dans la même transaction que le dossier d’origine est un entrant clôturé accessible au compte et que le nouveau courrier n’abaisse pas son niveau de confidentialité. La création du nouveau courrier, de la relation `FOLLOW_UP_TO`, des événements et de l’audit forme une seule transaction. Le dossier d’origine garde son état et ses pièces.

Un dossier inaccessible produit 404 sans révéler son contenu. Un dossier non clôturé produit 409 et un niveau inférieur produit 422. Ces refus sont audités. Aucune référence officielle n’est consommée avant ces contrôles. La fiche du nouveau courrier montre le lien dans les deux sens selon les droits de lecture habituels. Le circuit d’enregistrement normal reste inchangé quand `follow_up_to_id` est absent.

## Portée

Ce parcours guidé concerne les **nouveaux entrants** qui suivent un entrant clôturé. Les autres associations et les départs continuent d’utiliser les relations existantes. Aucun schéma de données ni droit d’accès n’est ajouté. Les correspondants du dossier précédent peuvent préremplir le formulaire, mais chaque nouveau courrier conserve son propre instantané de contact et ses propres pièces.

## Vérification locale

Les 16 tests ciblés couvrant la création du suivi, les liens existants et le contrat d’enregistrement ont réussi. Ils vérifient notamment l’absence de nouveau courrier si la source est inaccessible ou ouverte, la confidentialité, le lien dans les deux sens et le maintien de l’état du dossier clôturé. Un parcours Chromium isolé a réussi depuis la fiche clôturée jusqu’à la fiche du nouvel entrant lié. Ruff, ESLint, le build Next.js et `git diff --check` ont réussi. Seul le backend local a été reconstruit et remplacé ; `/ready` répond 200 et OpenAPI expose `follow_up_to_id`. La révision reste `0017_directory_contacts` et les effectifs locaux sont inchangés : 44 courriers, 40 contacts historiques, 39 documents et 1 contact partagé. La nouvelle action n’a pas été rejouée avec un compte Keycloak réel sur ces données locales.
