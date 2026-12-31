# Intégration locale des mots-clés — 28 décembre 2026

La migration additive `0015_keywords` crée `keywords` et `correspondence_keywords`. Elle ne modifie aucune table existante et ne classe automatiquement aucun courrier. Les libellés sont normalisés pour éviter les doublons ; les associations se modifient par une commande versionnée, auditée et réservée aux rôles autorisés.

## Point de reprise et activation

- Sauvegarde PostgreSQL personnalisée : `../backups/keywords-20261228-1798499034209/database.dump` (144 Kio), vérifiée avec `pg_restore -l`. Copie du code et des migrations du backend précédemment exécuté dans le même répertoire. La restauration de cette sauvegarde n'a pas été rejouée.
- La base principale était à `0014_personal_history`, avec 9 courriers et 2 archives. Après migration : `0015_keywords`, 2 nouvelles tables, toujours 9 courriers et 2 archives. PostgreSQL, stockage objet et Keycloak n'ont pas été recréés.
- L'image backend a été reconstruite et seul son conteneur a été remplacé. `/ready` répond `ready` ; OpenAPI expose `keyword` et les routes `GET`/`PUT` de mots-clés. Une lecture anonyme répond 401.

## Contrôles ciblés

- Trois tests SQLite réussis pour l'ajout sur un courrier existant, le filtrage, le refus de modification au lecteur d'archives, l'accès interunité et la recherche existante.
- Migration complète jusqu'à `0015_keywords` et test API de recherche par mot-clé réussis sur une base PostgreSQL jetable.
- TypeScript, ESLint, Ruff et `git diff --check` réussis. Le formulaire de mots-clés n'a pas encore été rejoué dans Chromium authentifié.

La base PostgreSQL jetable `sysgec_keyword_check_1798498879342` reste disponible localement pour les contrôles de développement ultérieurs. Aucune modification institutionnelle, aucun commit ni push n'a été effectué.
