# ADR 0012 — Visibilité des courriers nominatifs dans la vue d’entité

**Statut : accepté le 30 décembre 2026 par le maître d’ouvrage.**

## Décision

Dans « Courriers de mon entité », un courrier de niveau `NORMAL` affecté nominativement à un agent reste visible à cet agent, et non à ses collègues ou au seul responsable de l’unité. Une affectation collective sans agent nommé reste visible aux agents de traitement autorisés de l’unité. Les rôles transversaux déjà habilités, notamment le bureau du courrier et l’autorité de ventilation, conservent leurs droits propres hors de cette vue. Les niveaux sensibles continuent d’exiger l’affectation nominative et l’habilitation Keycloak appropriée.

Le filtre d’entité restreint la liste à l’unité responsable du compte ; il ne crée aucun droit de lecture supplémentaire. La fiche, la recherche, les pièces et l’historique appliquent la même portée individuelle. Les accès refusés restent auditables.

## Motif et conséquences

La responsabilité d’une unité ne vaut pas délégation de lecture de tous les dossiers nominatifs. Cette règle préserve le cloisonnement déjà appliqué par l’API et évite qu’un simple onglet de registre contourne l’affectation. Un responsable qui doit reprendre un dossier passe par une réaffectation métier tracée, selon les habilitations de ventilation existantes. Aucun changement de schéma ou de privilège n’est nécessaire.

La [recette des registres](../recette-registres-metier.md) et le test `test_personal_registers.py` couvrent le refus du courrier nominatif d’un collègue. La décision clôt l’arbitrage laissé ouvert lors de l’ajout de la vue d’entité.
