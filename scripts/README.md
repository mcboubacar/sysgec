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
