# Instructions de développement SYSGEC

`SPECIFICATION.md` est le cahier des charges fonctionnel et technique de référence. Les changements doivent respecter l’architecture de monolithe modulaire et l’ordre des phases dans `docs/implementation-plan.md`.

## Architecture et sécurité

- `backend/` : API FastAPI, logique métier, modèles SQLAlchemy et migrations Alembic.
- `frontend/` : interface Next.js, React et TypeScript strict.
- `workers/` : tâches asynchrones Celery selon les phases.
- `infrastructure/` et `scripts/` : exploitation, déploiement et opérations reproductibles.
- Le backend est l’autorité pour l’authentification, l’autorisation et les transitions métier.
- OIDC/Keycloak est l’autorité d’identité ; aucune authentification locale parallèle.
- Toute lecture métier applique RBAC, périmètre organisationnel et confidentialité.
- Aucun token, mot de passe ou contenu confidentiel dans les logs ; secrets hors code.
- Toute action métier significative et tout refus d’accès doivent être auditables.

## Conventions

- Python 3.12, typage explicite, Ruff ; API `/api/v1` et erreurs structurées.
- UUID pour les identifiants techniques, timestamps UTC, migrations obligatoires.
- Aucune modification générique d’un état métier : chaque transition est une commande dédiée et transactionnelle.
- Toute décision importante est documentée dans `docs/decisions/`.

## Validation

```bash
uv sync --project backend
uv run --project backend pytest
uv run --project backend ruff check backend
uv run --project backend alembic -c backend/alembic.ini upgrade head
npm --prefix frontend ci
npm --prefix frontend run typecheck
```

Les résultats doivent être réellement observés et reportés. Ne pas committer, pousser, déployer ou lancer une migration destructive sans autorisation explicite.

