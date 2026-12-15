# Interface frontend

Le frontend SYSGEC fournit désormais un premier poste de pilotage métier responsive : navigation vers registre, bannettes, archives, notifications et administration, indicateurs de flux, priorités et notifications récentes. La route `/registre` dispose d’un client API serveur typé et affiche explicitement les états non authentifié, indisponible, vide et chargé.

Le dashboard reste une vue de présentation jusqu’au branchement des données métier. Le flux OIDC serveur est maintenant préparé avec Authorization Code + PKCE, validation `state`/`nonce`, cookies `HttpOnly` chiffrés et routes `/api/auth/login`, `/api/auth/callback` et `/api/auth/logout`. La route registre appelle le backend avec le jeton de session uniquement côté serveur. Il reste à enregistrer le client `sysgec-frontend` dans le realm institutionnel et à fournir le secret de session hors du dépôt.

La direction visuelle utilise une palette institutionnelle bleu nuit, ivoire, teal et cuivre, avec navigation clavier visible, lien d’évitement, contraste contrôlé, responsive mobile et respect de `prefers-reduced-motion`.
