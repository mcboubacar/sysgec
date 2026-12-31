# Qualification du traitement des courriers sensibles — 29 décembre 2026

## Règle livrée

Le maître d’ouvrage a validé l’habilitation Keycloak de niveau, cumulative, pour tous les rôles métier. Un agent d’unité doit en outre disposer d’une affectation nominative active dans son unité. Les niveaux `RESTRICTED`, `CONFIDENTIAL` et `HIGHLY_CONFIDENTIAL` sont filtrés sur les fiches, les recherches métadonnées/mots-clés/OCR, les pièces, les tâches, les notifications, les rapports et les archives. Le circuit sortant reprend le plus haut niveau des arrivées liées et contrôle les intervenants. Les contributions collectives sensibles restent bloquées.

## Point de reprise et activation locale

- `backups/confidentiality-20261229T001500Z/database.dump` : dump PostgreSQL custom de 104 Kio, catalogue `pg_restore -l` lisible ; SHA-256 `7f61e152d169014d6e09e44d064cf38b56a79e6d0e9335bbd88dfac28e84473b`.
- `backups/confidentiality-20261229T001500Z/documents/` : quatre objets copiés depuis RustFS, sans modification du volume source.
- `backups/confidentiality-20261229T001500Z/keycloak-roles-before.json` : noms de rôles du domaine local avant ajout ; aucune identité ou attribution modifiée.
- Les droits de lecture du point de reprise sont limités au propriétaire local.
- La migration `0016_confidentiality_clearances` a été exécutée sur la base locale après une réussite sur PostgreSQL jetable sans volume. La révision observée est `0016_confidentiality_clearances`, avec trois rôles de niveau dans le catalogue et neuf courriers présents. Le backend seul a été reconstruit et redémarré ; PostgreSQL, RustFS et Keycloak n’ont pas été recréés.
- La commande de provisionnement a créé les trois rôles Keycloak. Aucun utilisateur ne les a reçus automatiquement.

## Contrôles observés

| Contrôle | Résultat |
| --- | --- |
| Suite complète `backend/tests` après implémentation de la matrice | Réussie, avec les tests marqués *skip* existants |
| Tests ciblés d’habilitations, de réponses et de workflow après les derniers ajustements | Réussis, sauf une attente historique mise à jour puis `test_phase1.py` réussi ; `test_correspondence_access.py` réussi après le filtrage du registre |
| `ruff check backend`, TypeScript, ESLint, `git diff --check` | Réussis |
| Build Next.js de production | Réussi après le dernier ajout d’affichage du niveau sortant |
| Migration complète sur PostgreSQL 16 jetable | Réussie ; révision `0016_confidentiality_clearances` et trois rôles constatés |
| Parcours Chromium isolé d’arrivée et ventilation sensible nominative | Un test réussi après l’ajustement du formulaire |
| Pile locale après activation | `GET /ready` : 200, nouvelle route dans OpenAPI, interface `/registre` : 200 |

## Limites de qualification

Une [recette locale complète sous Keycloak](recette-confidentialite-keycloak-2026-12-29.md) a ensuite validé les trois niveaux, les refus interunités, la recherche OCR et le circuit de réponse. La liste des candidats utilise les rôles locaux synchronisés à la connexion : une révocation Keycloak bloque immédiatement la lecture de l’agent, mais son nom peut rester proposé jusqu’à sa prochaine synchronisation. Les contributions interunités sensibles nécessitent un circuit nominatif avant ouverture. La validation par des utilisateurs pilotes sur une instance dédiée reste ouverte.

Mise à jour : [ADR-0014](decisions/ADR-0014-candidats-keycloak.md) corrige la limite de la liste des candidats par une vérification Keycloak directe, répétée lors de l'affectation nominative.

## Prochaine action proposée

Faire valider l’interface et les filtres par des utilisateurs pilotes sur une instance de recette dédiée, puis traiter leurs retours avant mise en service. Modèle recommandé : **2-Sol medium** ; monter à **GPT-6.3 Astra High** seulement si une refonte de la matrice s’avère nécessaire.
