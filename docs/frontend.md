# Interface frontend

Le frontend SYSGEC fournit désormais un premier poste de pilotage métier responsive : navigation vers registre, bannettes, archives, notifications et administration, indicateurs de flux, priorités et notifications récentes.

La page est volontairement découplée de l’API et de Keycloak à ce stade. Les textes et indicateurs sont des données de présentation ; aucune donnée métier n’est simulée côté backend. Le branchement suivant doit fournir un client API typé, la session OIDC, les états de chargement/erreur/absence de données et les écrans de détail prévus par [`docs/api.md`](api.md).

La direction visuelle utilise une palette institutionnelle bleu nuit, ivoire, teal et cuivre, avec navigation clavier visible, lien d’évitement, contraste contrôlé, responsive mobile et respect de `prefers-reduced-motion`.
