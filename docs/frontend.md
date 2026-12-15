# Interface frontend

Le frontend SYSGEC fournit désormais un premier poste de pilotage métier responsive : navigation vers registre, bannettes, archives, notifications et administration, indicateurs de flux, priorités et notifications récentes. La route `/registre` dispose d’un client API serveur typé et affiche explicitement les états non authentifié, indisponible, vide et chargé.

Le dashboard reste une vue de présentation jusqu’au branchement OIDC. La route registre ne simule aucune donnée : elle appelle le backend uniquement lorsqu’un jeton serveur de développement est configuré, et refuse l’accès sinon. Le prochain branchement doit fournir la session OIDC institutionnelle et les écrans de détail prévus par [`docs/api.md`](api.md).

La direction visuelle utilise une palette institutionnelle bleu nuit, ivoire, teal et cuivre, avec navigation clavier visible, lien d’évitement, contraste contrôlé, responsive mobile et respect de `prefers-reduced-motion`.
