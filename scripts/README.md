# Opérations de sauvegarde

Les scripts sauvegardent la base PostgreSQL au format custom, les objets du stockage S3-compatible RustFS, la configuration non secrète et, si `KEYCLOAK_EXPORT_FILE` est fourni, l’export de realm Keycloak.

```bash
AWS_CLI_IMAGE=amazon/aws-cli:2.27.28 \
AWS_CLI_NETWORK=sysgec_default \
AWS_ENDPOINT_URL=http://object-storage:9000 \
./scripts/backup.sh ./backups
```

La restauration est explicitement destructive et exige `CONFIRM_RESTORE=YES`. Elle doit être exécutée sur une base de restauration dédiée lors d’un exercice :

```bash
CONFIRM_RESTORE=YES PGDATABASE=sysgec_restore \
AWS_CLI_IMAGE=amazon/aws-cli:2.27.28 \
AWS_CLI_NETWORK=sysgec_default \
AWS_ENDPOINT_URL=http://object-storage:9000 \
./scripts/restore.sh ./backups/sysgec-<timestamp>
```

L’export de realm Keycloak reste fourni par l’outil d’administration Keycloak et doit être placé dans un fichier explicitement référencé par `KEYCLOAK_EXPORT_FILE`; aucun secret n’est copié automatiquement depuis `.env`.

## Démonstration locale

Après le démarrage de Compose, les données de démonstration peuvent être chargées dans la base locale :

```bash
docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U sysgec -d sysgec < scripts/seed-demo-data.sql
```

La seed est idempotente et alimente les comptes locaux `test-mail-office` et `test-admin` avec des courriers entrants, des courriers sortants et des notifications. Elle ne doit pas être exécutée sur une base de production.

Le [parcours de démonstration ARR-WF-0001 et DEP-2026-000001](../docs/workflow.md#démonstration-locale--arr-wf-0001-et-dep-2026-000001) décrit les deux circuits, les rôles et le résultat dans les Archives.
