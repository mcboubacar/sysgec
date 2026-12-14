#!/usr/bin/env bash
set -euo pipefail

BACKUP_ROOT="${1:-./backups}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
BACKUP_DIR="${BACKUP_ROOT%/}/sysgec-${STAMP}"
mkdir -p "${BACKUP_DIR}/documents"

: "${PGHOST:=127.0.0.1}"
: "${PGPORT:=55432}"
: "${PGDATABASE:=sysgec}"
: "${PGUSER:=sysgec}"
: "${AWS_BUCKET:=sysgec-documents}"
: "${AWS_ENDPOINT_URL:=http://127.0.0.1:9000}"
: "${AWS_ACCESS_KEY_ID:=sysgec}"
: "${AWS_SECRET_ACCESS_KEY:=sysgec-development-secret}"
: "${AWS_CLI_IMAGE:=}"
: "${AWS_CLI_NETWORK:=host}"
export PGHOST PGPORT PGDATABASE PGUSER

command -v pg_dump >/dev/null || { echo "pg_dump est requis" >&2; exit 1; }

mirror_documents() {
    if [[ -n "${AWS_CLI_IMAGE}" ]]; then
        local target_abs
        target_abs="$(cd "$1" && pwd)"
        docker run --rm --network "${AWS_CLI_NETWORK}" -v "${target_abs}:/backup" \
            -e AWS_ACCESS_KEY_ID -e AWS_SECRET_ACCESS_KEY -e AWS_DEFAULT_REGION=us-east-1 \
            "${AWS_CLI_IMAGE}" s3 sync "${AWS_BUCKET_URI}" /backup \
            --endpoint-url "${AWS_ENDPOINT_URL}"
    else
        command -v aws >/dev/null || { echo "aws CLI est requis" >&2; exit 1; }
        aws s3 sync "${AWS_BUCKET_URI}" "$1" --endpoint-url "${AWS_ENDPOINT_URL}"
    fi
}

export AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_DEFAULT_REGION=us-east-1
AWS_BUCKET_URI="s3://${AWS_BUCKET}"
pg_dump --format=custom --no-owner --file="${BACKUP_DIR}/database.dump"
mirror_documents "${BACKUP_DIR}/documents"
cp docker-compose.yml "${BACKUP_DIR}/docker-compose.yml"
cp .env.example "${BACKUP_DIR}/.env.example"

if [[ -n "${KEYCLOAK_EXPORT_FILE:-}" ]]; then
    cp -- "${KEYCLOAK_EXPORT_FILE}" "${BACKUP_DIR}/keycloak-realm.json"
fi

sha256sum "${BACKUP_DIR}/database.dump" > "${BACKUP_DIR}/SHA256SUMS"
printf 'Sauvegarde créée : %s\n' "${BACKUP_DIR}"
