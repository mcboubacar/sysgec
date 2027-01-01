# SYSGEC

Application institutionnelle de gestion électronique du courrier administratif. Le cahier des charges complet est dans [`SPECIFICATION.md`](SPECIFICATION.md).

**Vitrine bilingue** · [Français](https://mcboubacar.github.io/sysgec/fr/) · [العربية](https://mcboubacar.github.io/sysgec/ar/)

Quand l’application sera accessible, renseignez l’URL HTTPS de sa page de connexion dans la variable de dépôt `SYSGEC_PAGES_LOGIN_URL`, sous [Settings → Secrets and variables → Actions → Variables](https://github.com/mcboubacar/sysgec/settings/variables/actions). Pour republier la vitrine, ouvrez [Publish SYSGEC landing page](https://github.com/mcboubacar/sysgec/actions/workflows/pages.yml), cliquez sur **Run workflow** et sélectionnez la branche `sysgec`. Le bouton **Se connecter** reste masqué tant que la variable est absente ou vide.

Les phases 1 à 7 fournissent le socle technique, l’organisation, l’authentification OIDC, les workflows entrant/départ, le dépôt documentaire sécurisé, l’OCR asynchrone, la recherche, l’archivage, les notifications internes, les tableaux de bord, les exports contrôlés, la sécurité applicative, la résilience, la sauvegarde/restauration et la supervision. Le frontend dispose maintenant d’un premier poste de pilotage métier ; son branchement API/OIDC et ses écrans détaillés restent à finaliser. Le détail figure dans [`docs/implementation-plan.md`](docs/implementation-plan.md).

Pour une première installation, copiez `.env.example` vers `.env`, puis démarrez le projet Compose `sysgec`.

```bash
cp .env.example .env
docker compose up --build
```

Pour une installation existante, conservez votre fichier `.env` et votre clé RustFS. Le Compose principal charge la clé depuis le [fichier local RustFS](docs/deployment.md).

API : `http://localhost:8000/docs` — Frontend : `http://localhost:3000`.

Vérifications phase 7 : `uv run ... pytest` (11 tests), typecheck/build frontend, Playwright Chromium, audit npm et exercice sauvegarde/restauration. Les profils `edge` et `monitoring` s’activent avec `docker compose --profile edge --profile monitoring up`.

Pour un poste où les ports 80/443 sont déjà utilisés, lancer l’edge local avec `CADDY_HTTP_PORT=8088 CADDY_HTTPS_PORT=8443 docker compose --profile edge up -d caddy`.

## Publier sur GitHub et GitLab

La branche `sysgec` est la branche par défaut des deux dépôts `mcboubacar/sysgec`. Depuis un clone configuré pour la publication, utilisez les commandes suivantes après avoir créé vos commits.

```bash
git switch sysgec
git push
```

Cette commande envoie uniquement `sysgec` aux deux dépôts, sans opération de fusion. GitLab reçoit automatiquement `ci.skip` et affiche le pipeline de branche comme ignoré, avec zéro job exécuté. Sur GitHub, le [workflow Pages](.github/workflows/pages.yml) republie la vitrine à chaque push sur `sysgec`.

### Configuration d’un nouveau clone

Assurez-vous d’avoir un accès en écriture aux deux dépôts, avec une authentification HTTPS sur GitHub et SSH sur GitLab. Exécutez ces commandes une fois dans le clone.

```bash
git switch sysgec
sysgec_push_config="$(git rev-parse --git-common-dir)/config.sysgec-push"
git config --file "$sysgec_push_config" remote.publication.url git@gitlab.com:mcboubacar/sysgec.git
git config --file "$sysgec_push_config" --replace-all remote.publication.pushurl git@gitlab.com:mcboubacar/sysgec.git
git config --file "$sysgec_push_config" --add remote.publication.pushurl https://github.com/mcboubacar/sysgec.git
git config --file "$sysgec_push_config" remote.publication.push refs/heads/sysgec:refs/heads/sysgec
git config --file "$sysgec_push_config" branch.sysgec.pushRemote publication
git config --file "$sysgec_push_config" push.pushOption ci.skip
git config --local includeIf.onbranch:sysgec.path config.sysgec-push
```

La configuration de publication est locale au clone et s’applique uniquement quand `sysgec` est active. Pour vérifier les deux destinations avant de publier, utilisez `git push --dry-run`.

