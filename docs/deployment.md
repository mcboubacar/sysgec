# Déploiement

Le `docker-compose.yml` fournit PostgreSQL, Keycloak, RustFS (S3-compatible), Redis, ClamAV, backend, worker, scheduler Celery Beat et frontend pour le développement. Le bucket S3 est initialisé par `object-storage-init` avant les dépôts ; en production, utiliser un bucket privé S3 compatible, des secrets externes, des réseaux privés, TLS via Caddy, sauvegardes coordonnées et une validation de restauration. Le worker et le scheduler partagent les variables de base de données, Redis et OCR du backend.

Les profils `edge` et `monitoring` ajoutent Caddy, Prometheus et Grafana. Le endpoint `/metrics` reste destiné au réseau interne ; Caddy est le seul point d’entrée à publier en production. Les images locales sont épinglées pour PostgreSQL, RustFS, Redis, ClamAV, Prometheus et Grafana ; leur actualisation doit passer par une revue de sécurité.

Les ports hôte Caddy sont configurables par `CADDY_HTTP_PORT` et `CADDY_HTTPS_PORT` ; cette possibilité sert surtout au développement local lorsque 80 ou 443 sont déjà utilisés. En production, conserver un binding contrôlé sur les ports TLS publiés par l’infrastructure.

Le renommage vers SYSGEC aligne également les identifiants de base de données, bucket objet, audience OIDC, package et projet Compose sur `sysgec`. Pour une installation existante, sauvegarder puis migrer explicitement les volumes et les ressources persistantes avant de basculer ; une nouvelle installation peut utiliser directement `.env.example`.

En développement, Keycloak charge automatiquement `infrastructure/keycloak/sysgec-realm.json`. Cette définition est un bootstrap local : pour l’institution, remplacer le realm, le client, les redirections, les origines et les utilisateurs par une configuration administrée hors dépôt. Le client doit conserver Authorization Code avec PKCE S256 et l’audience `sysgec-api` afin que le backend puisse valider les jetons.

