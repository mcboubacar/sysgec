# SYSGEC

Application institutionnelle de gestion électronique du courrier administratif. Le cahier des charges complet est dans [`SPECIFICATION.md`](SPECIFICATION.md).

Les phases 1 à 7 fournissent le socle technique, l’organisation, l’authentification OIDC, les workflows entrant/départ, le dépôt documentaire sécurisé, l’OCR asynchrone, la recherche, l’archivage, les notifications internes, les tableaux de bord, les exports contrôlés, la sécurité applicative, la résilience, la sauvegarde/restauration et la supervision. Le frontend dispose maintenant d’un premier poste de pilotage métier ; son branchement API/OIDC et ses écrans détaillés restent à finaliser. Le détail figure dans [`docs/implementation-plan.md`](docs/implementation-plan.md).

```bash
cp .env.example .env
docker compose up --build postgres keycloak object-storage object-storage-init redis antivirus backend worker scheduler frontend
```

API : `http://localhost:8000/docs` — Frontend : `http://localhost:3000`.

Vérifications phase 7 : `uv run ... pytest` (11 tests), typecheck/build frontend, Playwright Chromium, audit npm et exercice sauvegarde/restauration. Les profils `edge` et `monitoring` s’activent avec `docker compose --profile edge --profile monitoring up`.

Pour un poste où les ports 80/443 sont déjà utilisés, lancer l’edge local avec `CADDY_HTTP_PORT=8088 CADDY_HTTPS_PORT=8443 docker compose --profile edge up -d caddy`.

