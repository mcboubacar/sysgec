# Qualification fonctionnelle du périmètre retenu — 28 décembre 2026

**Archive de jalon.** Ce rapport décrit l’état du 28 décembre. Le traitement local des trois niveaux sensibles a été qualifié ensuite et la [clôture actualisée du 30 décembre](cloture-fonctionnelle-2026-12-30.md) fait foi pour le périmètre courant et les reports décidés.

## Périmètre

Le développement retenu couvre le circuit des courriers `NORMAL`, la recherche par référence, fiche, mot-clé structuré et contenu OCR, les liens entre courriers, les archives, rapports, rôles et unités. L'interface arabe/RTL et le traitement par les unités des courriers `RESTRICTED`, `CONFIDENTIAL` et `HIGHLY_CONFIDENTIAL` sont explicitement reportés. L'enregistrement de leur niveau reste possible au bureau du courrier, avec un avertissement dans le formulaire. Aucun droit n'est ouvert par ce report.

## Preuves réutilisées sans nouvelle recette générale

- La [recette isolée sous Keycloak](recette-recherche-keycloak-2026-12-26.md) a validé les trois modes de recherche, le texte extrait de PDF et de scans, le cloisonnement entre deux unités, et les principaux circuits métier. Elle précède l'ajout des mots-clés structurés et des liens génériques.
- L'[intégration E1–E6](integration-e1-e6-2026-12-26.md) a conservé les données et volumes de la pile locale après point de reprise et contrôles de restauration isolés.
- Les [mots-clés structurés](integration-keywords-2026-12-28.md) ont été testés sur SQLite et PostgreSQL jetable, puis activés sur la base locale par migration additive `0015_keywords` après sauvegarde.
- Les [liens entre courriers](relations-courriers-2026-12-28.md) ont été vérifiés par API et sont actifs sur le backend local, sans migration supplémentaire.

## Contrôles de clôture de développement

| Contrôle | Résultat observé |
| --- | --- |
| Suite backend complète, avant les trois nouveaux cas de confidentialité | Code de sortie 0 ; quelques scénarios explicitement sautés. |
| Contrôle ciblé des accès aux courriers | 51 tests réussis, dont les trois niveaux reportés avec une affectation nominative active. La fiche, les mots-clés, les liens, le registre et la recherche restent inaccessibles à l'agent. |
| Compilation de production Next.js | Réussie. Le texte d'avertissement ajouté ensuite a passé le typecheck et ESLint. |
| Chromium isolé, nouveaux formulaires | 1 scénario réussi : mots-clés, lien, navigation vers une archive et retrait des boutons d'édition au lecteur. API simulée et session jetable ; aucun secret ni donnée de la pile principale utilisés. |
| Ruff et intégrité des différences | Ruff réussi sur le backend ; `git diff --check` réussi. |

Les résultats Chromium des nouveaux formulaires ne constituent pas une recette sous Keycloak. La recette Keycloak antérieure reste la preuve des parcours de recherche par fiche, OCR et périmètre. Les utilisateurs pilotes devront juger l'ergonomie des nouveaux filtres sur un jeu dédié, lorsque leurs comptes et l'instance de recette seront disponibles.

## Écarts et suite

- Le traitement des trois niveaux de confidentialité supérieurs à `NORMAL` et l'interface arabe/RTL restent hors du périmètre retenu. Une ouverture future des niveaux sensibles exige la [matrice métier](confidentialite-arbitrage.md).
- La validation pilote et la qualification d'une instance institutionnelle ne sont pas acquises. Aucune mise en service institutionnelle n'a été effectuée.
- La prochaine étape utile est une validation pilote ciblée des filtres et des liens sur l'instance de recette dédiée, puis le traitement de ses retours. Modèle recommandé : **2‑Sol medium** ; Astra n'est pas nécessaire pour la préparation et le suivi de cette recette.
