#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="${1:?Usage: CONFIRM_RESTORE=YES $0 <backup-directory>}"
if [[ "${CONFIRM_RESTORE:-}" != "YES" ]]; then
    echo "Restauration destructive bloquée : définir CONFIRM_RESTORE=YES explicitement" >&2
    exit 2
fi
[[ -f "${BACKUP_DIR}/database.dump" ]] || { echo "database.dump introuvable" >&2; exit 1; }
[[ -d "${BACKUP_DIR}/documents" ]] || { echo "répertoire documents introuvable" >&2; exit 1; }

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

command -v pg_restore >/dev/null || { echo "pg_restore est requis" >&2; exit 1; }

restore_documents() {
    if [[ -n "${AWS_CLI_IMAGE}" ]]; then
        local source_abs
        source_abs="$(cd "$1" && pwd)"
        docker run --rm --network "${AWS_CLI_NETWORK}" -v "${source_abs}:/source:ro" \
            -e AWS_ACCESS_KEY_ID -e AWS_SECRET_ACCESS_KEY -e AWS_DEFAULT_REGION=us-east-1 \
            "${AWS_CLI_IMAGE}" s3 sync /source "${AWS_BUCKET_URI}" \
            --endpoint-url "${AWS_ENDPOINT_URL}"
    else
        command -v aws >/dev/null || { echo "aws CLI est requis" >&2; exit 1; }
        aws s3 sync "$1" "${AWS_BUCKET_URI}" --endpoint-url "${AWS_ENDPOINT_URL}"
    fi
}

export AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_DEFAULT_REGION=us-east-1
AWS_BUCKET_URI="s3://${AWS_BUCKET}"
pg_restore --clean --if-exists --no-owner --dbname="${PGDATABASE}" "${BACKUP_DIR}/database.dump"
restore_documents "${BACKUP_DIR}/documents"
printf 'Restauration terminée depuis : %s\n' "${BACKUP_DIR}"
