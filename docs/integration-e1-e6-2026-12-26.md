# Intégration locale des correctifs E1 à E6 du 26 décembre 2026

Le projet Compose `sysgec` utilise le backend et le frontend corrigés. Seul le conteneur backend a été remplacé. Le frontend lit les sources montées. Le schéma reste à `0014_personal_history`. Les données existantes n’ont fait l’objet d’aucune régularisation automatique.

## Périmètre et preuves

Le [patch de recette](correctifs/sysgec-e1-e6.patch) a été appliqué sur une copie de l’état de travail puis, après sauvegarde, sur les sources principales. Son SHA-256 correspond au [rapport initial](recette-e1-e6-2026-12-26.md). Les 17 fichiers intégrés étaient identiques à la copie testée avant la mise à jour du statut de l’[ADR 0009](decisions/ADR-0009-ventilation-archivage.md). Les différences avec le candidat initial portaient exclusivement sur les trois modes de recherche dans l’API, le client et la documentation.

| Écart | Comportement vérifié en test isolé |
|---|---|
| E1 | Création et relecture des 12 combinaisons de priorité et de confidentialité. |
| E2 | Copie pour information, refus des doublons, régularisation habilitée avec un seul responsable actif. |
| E3 | Refus des motifs blancs de classement et de réouverture. |
| E4 | Reprise du scan validé, contrôle d’intégrité et justification requise en cas d’absence historique. |
| E5 | Réouverture et réarchivage sur une seule fiche, avec contrôle des conflits concurrents. |
| E6 | Modification d’un signé refusée et auditée sans le texte proposé. |

La suite backend a réussi **259 tests**. Les scénarios avec écritures ont utilisé des bases jetables. Après identification de PostgreSQL 14 par défaut dans le répertoire temporaire, les six scénarios de concurrence et les 17 contrôles métier ciblés ont également réussi avec PostgreSQL 16 explicitement sélectionné et migré. Ces décomptes se recoupent. Les parcours API utilisaient des identités et un stockage de test.

Les sept scénarios Chromium ont réussi sur la copie isolée, dont la saisie d’arrivée, la copie, la régularisation et le classement avec session fictive et API simulée. Ruff et le formatage ont réussi sur 55 fichiers, ainsi que TypeScript, ESLint et la compilation Next.js avec Webpack.

## Point de reprise et contrôle de la pile principale

Le dossier privé hors Git `backups/sysgec-avant-e1-e6-20261226T2207Z/` contient le manifeste `SHA256SUMS`, les sources locales, les identifiants des images et les éléments de reprise. Il contient des secrets et doit rester à accès restreint. Le planificateur a été suspendu, les tâches Celery et files Redis contrôlées, puis les écritures interrompues pendant la copie. PostgreSQL est resté en service. RustFS et Keycloak ont été arrêtés proprement puis relancés dans leurs conteneurs d’origine.

- Le premier client de restauration PostgreSQL 14 a refusé le format du dump. La restauration du fichier `database.dump` sous PostgreSQL 16 a reproduit les effectifs et empreintes des 24 tables sur une instance isolée.
- Le volume RustFS a été archivé en lecture seule dans `rustfs.tar`. Après bascule, les quatre objets AES256 de la source ont été relus avec les mêmes tailles et SHA-256. Les références des versions, signatures et deux archives concordent. La restauration physique de cette archive RustFS sur une deuxième instance n’a pas été rejouée.
- L’export hors ligne de la copie H2 a produit huit identités et huit clients. Après reprise, le client API s’est authentifié, les deux profils témoins étaient actifs avec leurs identifiants initiaux et le formulaire OIDC était accessible.
- Les empreintes des 24 tables et les montages de données concordent après bascule. L’API est prête, le contrat OpenAPI expose les nouveaux champs et les trois modes de recherche. L’historique et les archives refusent les requêtes anonymes. Les pages de saisie et de recherche demandent une connexion. Celery répond, Redis ne présente aucune tâche en file ou non acquittée, Prometheus indique `up=1` et Grafana indique une base opérationnelle.

## Retour arrière et suite

En cas de régression applicative, vérifier le manifeste et isoler toute modification postérieure. Reprendre l’image locale `sysgec-backend:avant-e1e6-2207` et les fichiers applicatifs correspondants de `sources.tar.gz` après comparaison. Recréer uniquement le backend et vérifier le frontend monté. Conserver les écritures postérieures. Pour un incident de données, suivre la [procédure de restauration sur cible séparée](restauration.md).

La prochaine recette proposée couvre les parcours écran avec de vrais profils Keycloak sur la pile isolée, dont la recherche par fiche et par contenu OCR et les refus interunités. Les habilitations au-delà du niveau normal et la validation pilote restent à confirmer. Aucun déploiement institutionnel.
