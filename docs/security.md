# Sécurité

Phase 1 vérifie les jetons OIDC via JWKS, issuer et audience, refuse les utilisateurs non provisionnés, sépare les rôles fonctionnels des sujets OIDC et enregistre les actions d’authentification/organisation dans `audit_logs`. Le registre initial est réservé à `MAIL_OFFICE` et `ROUTING_AUTHORITY`, puis la phase 3 autorise la lecture par `UNIT_MANAGER`/`CASE_OFFICER` uniquement dans l’entité responsable. La phase 4 verrouille les versions signées et ne revendique pas de signature électronique cryptographique. `SYSTEM_ADMIN` n’obtient pas de lecture métier implicite. Les secrets sont fournis par variables d’environnement.

Les pièces jointes sont contrôlées par taille, type déclaré, extension et signature binaire, puis analysées par ClamAV. Elles restent en quarantaine si le scanner est indisponible ou signale une menace ; elles ne sont jamais téléchargeables dans cet état. Le bucket objet est privé et l’API ne renvoie qu’une URL présignée après le contrôle d’accès métier. Les noms de fichiers sont neutralisés dans les clés et les condensats SHA-256 permettent l’intégrité.

Les notifications sont filtrées par `recipient_user_id`, et les tableaux de bord/exports appliquent le rôle et le périmètre organisationnel avant toute agrégation ou génération de fichier. Les exports ne contiennent que les métadonnées de correspondance prévues ; aucun contenu OCR ou document binaire n’est exporté par ces endpoints.

La phase 7 ajoute `TrustedHostMiddleware`, CORS limité à l’origine frontend déclarée, en-têtes `nosniff`/`DENY`/CSP, limitation de débit Redis activable en production, readiness séparée de liveness et métriques internes. Les secrets de développement restent des placeholders et doivent être remplacés avant toute exposition réseau.

À compléter : rotation et gestion externe des secrets, rate limiting distribué, CSRF selon le mode de session frontend, audit append-only renforcé, CORS effectif, tests d’intrusion et durcissement des images OCR.

