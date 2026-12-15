# Interface frontend

Le frontend SYSGEC fournit désormais un premier poste de pilotage métier responsive : navigation vers registre, bannettes, archives, notifications et administration, indicateurs de flux, priorités et notifications récentes. La route `/registre` dispose d’un client API serveur typé et affiche explicitement les états non authentifié, indisponible, vide et chargé.

Le dashboard reste une vue de présentation jusqu’au branchement des données métier. Le flux OIDC serveur est maintenant préparé avec Authorization Code + PKCE, validation `state`/`nonce`, cookies `HttpOnly` chiffrés et routes `/api/auth/login`, `/api/auth/callback` et `/api/auth/logout`. La route registre appelle le backend avec le jeton de session uniquement côté serveur. Il reste à enregistrer le client `sysgec-frontend` dans le realm institutionnel et à fournir le secret de session hors du dépôt.

Pour le développement local, Keycloak importe [`infrastructure/keycloak/sysgec-realm.json`](../infrastructure/keycloak/sysgec-realm.json) avec le client public `sysgec-frontend`, PKCE S256, la redirection `http://localhost:3000/api/auth/callback` et l’audience `sysgec-api`. Aucun utilisateur ni mot de passe n’est versionné ; l’identité E2E doit être créée localement avec les rôles applicatifs requis et provisionnée dans la base SYSGEC avec le même `oidc_subject`.

Le parcours Playwright authentifié est activé avec `PLAYWRIGHT_OIDC_USERNAME` et `PLAYWRIGHT_OIDC_PASSWORD`. Il vérifie la connexion Keycloak, la présence de la session serveur, l’accès au registre et la déconnexion. Les secrets sont fournis par l’environnement et ne sont jamais stockés dans le dépôt.

La direction visuelle utilise une palette institutionnelle bleu nuit, ivoire, teal et cuivre, avec navigation clavier visible, lien d’évitement, contraste contrôlé, responsive mobile et respect de `prefers-reduced-motion`.
