# Déploiement

Le `docker-compose.yml` fournit PostgreSQL, Keycloak, RustFS (S3-compatible), Redis, ClamAV, backend, worker, scheduler Celery Beat et frontend pour le développement. Le bucket S3 est initialisé par `object-storage-init` avant les dépôts ; en production, utiliser un bucket privé S3 compatible, des secrets externes, des réseaux privés, TLS via Caddy, sauvegardes coordonnées et une validation de restauration. Le worker et le scheduler partagent les variables de base de données, Redis et OCR du backend.

Le projet Compose `sysgec` utilise ce fichier unique. La [procédure de restauration](restauration.md) détaille les sauvegardes coordonnées et la vérification sur des volumes séparés. Les essais qui réinitialisent leurs données doivent utiliser une base dédiée.

L’image backend copie `uv.lock`, vérifie sa cohérence avec `pyproject.toml` pendant la construction et adapte le chemin Alembic à `/app/alembic`. Elle s’exécute sous l’utilisateur non privilégié `sysgec` (UID 10001). Après sauvegarde, une migration peut être exécutée dans un conteneur éphémère avec `docker compose run --rm --no-deps backend alembic upgrade head`. Vérifier ensuite `alembic_version` et les effectifs métier avant de relancer l’API. L’image frontend de production est construite par `frontend/Dockerfile` à partir de `package-lock.json` et lance `next start` sur le port 3000. Ces constructions locales ne remplacent pas la validation des images et services institutionnels.

Pour le chiffrement côté serveur de RustFS, le Compose charge `${HOME}/.config/sysgec/rustfs-sse.env` si le fichier existe. Ce fichier hors dépôt contient `RUSTFS_SSE_S3_MASTER_KEY` et doit rester accessible au seul propriétaire. Définissez `SYSGEC_RUSTFS_ENV_FILE` pour utiliser un autre chemin. Si l’installation utilisait `compose.rustfs.yml`, démarrez désormais avec le Compose principal seul et conservez la même clé pour relire les objets déjà chiffrés. Une nouvelle installation qui utilise le chiffrement doit fournir sa clé avant les premiers dépôts.

Les profils `edge` et `monitoring` ajoutent Caddy, Prometheus et Grafana. Le endpoint `/metrics` reste destiné au réseau interne ; Caddy est le seul point d’entrée à publier en production. Les images locales sont épinglées pour PostgreSQL, RustFS, Redis, ClamAV, Prometheus et Grafana ; leur actualisation doit passer par une revue de sécurité.

### Supervision locale

Depuis la racine du projet, démarrer uniquement les services de supervision avec `docker compose --profile monitoring up -d --no-deps prometheus grafana` lorsque le backend est déjà opérationnel. Prometheus est accessible sur `http://127.0.0.1:9090` et Grafana sur `http://127.0.0.1:3001`. Dans Prometheus, vérifier **Status → Targets** : `sysgec-backend` doit être `UP`. La requête `up{job="sysgec-backend"}` doit renvoyer `1`. Une requête API produit ensuite des séries `sysgec_http_requests_total` et `sysgec_http_request_duration_seconds_bucket` ; Grafana charge automatiquement le tableau de bord **SYSGEC → SYSGEC — Exploitation API** avec disponibilité, débit par code HTTP, latence p95, refus 429/503 et demandes de jeton de service Keycloak. Une série sans trafic peut rester absente. Le service Grafana utilise ses paramètres d'administration locaux ; définir des identifiants propres à chaque environnement avant tout accès partagé.

Ce tableau de bord concerne l'exploitation technique et ne présente pas de données métier. Les seuils, les destinataires d'alertes et la surveillance des échecs OCR restent à définir avec l'exploitant avant la mise en service institutionnelle. L'arrêt local sans suppression des données se fait avec `docker compose --profile monitoring stop prometheus grafana`.

Les ports hôte Caddy sont configurables par `CADDY_HTTP_PORT` et `CADDY_HTTPS_PORT` ; cette possibilité sert surtout au développement local lorsque 80 ou 443 sont déjà utilisés. En production, conserver un binding contrôlé sur les ports TLS publiés par l’infrastructure.

Le renommage vers SYSGEC aligne également les identifiants de base de données, bucket objet, audience OIDC, package et projet Compose sur `sysgec`. Pour une installation existante, sauvegarder puis migrer explicitement les volumes et les ressources persistantes avant de basculer ; une nouvelle installation peut utiliser directement `.env.example`.

En développement, Keycloak charge automatiquement `infrastructure/keycloak/sysgec-realm.json`. Cette définition est un bootstrap local : pour l’institution, remplacer le realm, le client, les redirections, les origines et les utilisateurs par une configuration administrée hors dépôt. Le client doit conserver Authorization Code avec PKCE S256 et l’audience `sysgec-api` afin que le backend puisse valider les jetons.


## Préparation institutionnelle

**État au 25 décembre 2026 — préparation hors ligne.** Le [modèle institutionnel](../infrastructure/institution/compose.yaml) est autonome et porte le nom `sysgec-institution`. Il ne surcharge pas le Compose de développement et ne reprend ni ses volumes ni son domaine Keycloak. La pile principale conserve son Compose unique. Ne pas fusionner les deux configurations.

### Hypothèses à confirmer avec l’institution

- L’institution fournit PostgreSQL, Keycloak, un stockage S3 privé chiffré, Redis, ClamAV et la supervision. Le modèle couvre le frontend, l’API, le worker, une instance de Celery Beat et Caddy. Si un service externe manque, revoir le modèle avant toute mise en service.
- Le DNS public pointe vers Caddy. Seul le port 443 est publié. Le [Caddyfile](../infrastructure/institution/Caddyfile) laisse les routes de connexion et de téléchargement au serveur Next.js et bloque l’API interne, les métriques et la documentation technique. Autoriser les sorties vers les seuls services requis. Restreindre ClamAV à un segment privé protégé.
- Les trois images doivent être validées, analysées et référencées par leur empreinte SHA-256. L’image backend doit contenir le code testé, les migrations et les langues OCR. L’image frontend doit lancer le serveur Next.js de production sur le port 3000. Le [correctif de découverte OIDC](../infrastructure/institution/oidc.patch) est intégré à `frontend/lib/oidc.ts` depuis le 26 décembre 2026. Construire l’image directement depuis ces sources. La commande `git apply --reverse --check infrastructure/institution/oidc.patch` permet de confirmer sa présence sans modifier les fichiers.
- Les trois images doivent être validées, analysées et référencées par leur empreinte SHA-256. L’image backend doit contenir le code testé, les migrations et les langues OCR. L’image frontend doit lancer le serveur Next.js de production sur le port 3000. Construire les images applicatives avec `docker build -t <image-backend> backend` et `docker build -t <image-frontend> frontend`, puis publier leurs empreintes de registre après revue. Le [correctif de découverte OIDC](../infrastructure/institution/oidc.patch) est intégré à `frontend/lib/oidc.ts` depuis le 26 décembre 2026. La commande `git apply --reverse --check infrastructure/institution/oidc.patch` permet de confirmer sa présence sans modifier les fichiers.
- Utiliser un domaine Keycloak dédié, adossé à une base persistante administrée. Déclarer le client public `sysgec-frontend` avec Authorization Code, PKCE S256, l’origine HTTPS exacte et le retour `/api/auth/callback`. Autoriser le retour de déconnexion sur le chemin exact `/connexion` de cette même origine. Configurer l’audience `sysgec-api`, les rôles métier et l’attribut `sysgec_unit_code`. Restreindre le compte de service à la lecture nécessaire selon l’[ADR 0002](decisions/ADR-0002-oidc-authorization.md). Interdire l’import des identités, secrets, jeux de données et clients de démonstration.
- Dimensionner la limitation par adresse au point d’entrée de l’institution. L’API voit les appels du serveur Next.js sous une adresse partagée. Régler `API_BUDGET` en requêtes par minute pour ce trafic agrégé et définir `WORKER_CONCURRENCY` selon la mémoire disponible. Le test de charge local ne fixe aucun seuil de production.

### Préparer et contrôler les paramètres

Depuis [infrastructure/institution](../infrastructure/institution/), utiliser les quatre fichiers `.env.example` comme modèles. Créer les fichiers définitifs hors dépôt dans un répertoire d’accès restreint, alimenté par le gestionnaire de secrets de l’institution. Réserver leur lecture au compte d’exploitation. Ne jamais publier le rendu complet de Compose.

| Fichier externe | Contenu attendu |
|---|---|
| `parameters.env` | Chemin absolu `CONFIG_DIR`, domaine sans protocole, émetteur HTTPS finissant par `/realms/<domaine>`, images épinglées, budget API et concurrence OCR positive |
| `services.env` | URL PostgreSQL `postgresql+psycopg` avec `sslmode=verify-full`, URL Redis `rediss` avec authentification et `ssl_cert_reqs=required`, point S3 HTTPS, bucket privé, région, clés dédiées et hôte ClamAV |
| `identity.env` | Audience, identifiant du client de service et secret technique propres au domaine |
| `session.env` | Secret de session aléatoire dédié au frontend, au moins 32 caractères |
| `fullchain.pem`, `privkey.pem` | Chaîne TLS du domaine et clé privée correspondante, accessibles en lecture à Caddy |

Prévoir les autorités de certification nécessaires dans les images, y compris celles de PostgreSQL et Redis. Faire contrôler les droits minimaux des comptes, la rotation des secrets et la lisibilité d’un objet chiffré de test. Restreindre l’accès à Docker, dont les opérateurs peuvent consulter les variables des conteneurs.

Le contrôle suivant lit la configuration sans démarrer de service. Adapter le chemin du fichier externe.

```bash
python3 infrastructure/institution/check.py /etc/sysgec/parameters.env
```

Le contrôle local a accepté un jeu fictif et refusé un émetteur HTTP, un budget nul, une concurrence OCR nulle, une image non épinglée, un domaine vide et un secret de session absent. Caddy a validé sa configuration sans réseau avec un certificat temporaire. Sur la copie frontend, un échec de découverte suivi de 30 appels simultanés a donné une seule nouvelle découverte. TypeScript, ESLint et la compilation Next.js avec Webpack ont réussi.

### Conditions avant mise en service

1. Confirmer les services externes, les droits réseau, l’origine OIDC, le certificat réel, les sources de temps et les objectifs de disponibilité, de latence et de reprise.
2. Vérifier les images et le schéma Alembic attendu sur une préproduction dédiée. Tester une [restauration coordonnée](restauration.md) des données, des objets, des clés et de la base Keycloak institutionnelle. Prévoir un retour aux images antérieures et une restauration cohérente si le schéma change.
3. En préproduction, vérifier HTTPS, la connexion et la déconnexion, la révocation des rôles, les refus interunités, les archives, l’OCR bilingue et les rappels à cadence réelle. Tester les limites de débit avec les volumes attendus.
4. Raccorder Prometheus au réseau privé autorisé pour lire `backend:8000/metrics` et Grafana à cette source. Surveiller les latences par route, les 429 et 503, les demandes de jeton de service et les échecs OCR. Vérifier que le collecteur utilise un en-tête Host autorisé.
5. Obtenir l’accord de l’exploitation et la validation métier des pilotes avant toute bascule. Les contrôles statiques ne prouvent ni la connectivité aux services institutionnels ni la validité du certificat réel.
