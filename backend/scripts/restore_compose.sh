#!/usr/bin/env bash
set -Eeuo pipefail

if [[ $# -ne 1 ]]; then
    echo "Usage : MNEMIA_RESTORE_CONFIRM=RESTORE $0 <dossier-de-sauvegarde>" >&2
    exit 2
fi
if [[ "${MNEMIA_RESTORE_CONFIRM:-}" != RESTORE ]]; then
    echo "Restauration refusée : elle remplace la base et le volume document-files. Relance avec MNEMIA_RESTORE_CONFIRM=RESTORE après vérification." >&2
    exit 2
fi

backup_dir="$(CDPATH= cd -- "$1" && pwd)"
script_dir="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
project_root="$(CDPATH= cd -- "$script_dir/../.." && pwd)"
compose=(docker compose --project-directory "$project_root" -f "$project_root/docker-compose.yml")

"$script_dir/verify_compose_backup.sh" "$backup_dir"
echo "Attention : PostgreSQL et les PDF privés actuels seront remplacés par cette sauvegarde."

running_services="$("${compose[@]}" ps --services --status running)"
api_was_running=false
worker_was_running=false
grep -Fxq api <<<"$running_services" && api_was_running=true || true
grep -Fxq worker <<<"$running_services" && worker_was_running=true || true
finish_restore() {
    local result=$?
    trap - EXIT
    if [[ "$result" -eq 0 ]]; then
        if [[ "$api_was_running" == true ]]; then
            "${compose[@]}" start api >/dev/null || true
        fi
        if [[ "$worker_was_running" == true ]]; then
            "${compose[@]}" start worker >/dev/null || true
        fi
    else
        echo "La restauration a échoué; l’API et le worker restent arrêtés pour éviter d’utiliser un état partiel." >&2
    fi
    exit "$result"
}
trap finish_restore EXIT

"${compose[@]}" stop api worker >/dev/null
"${compose[@]}" exec -T db sh -c \
    'dropdb --if-exists --force -U "$POSTGRES_USER" "$POSTGRES_DB" && createdb -U "$POSTGRES_USER" -T template0 "$POSTGRES_DB"'
"${compose[@]}" exec -T db sh -c \
    'pg_restore --exit-on-error --no-owner --no-acl -U "$POSTGRES_USER" -d "$POSTGRES_DB" -' \
    < "$backup_dir/postgres.dump"

# Remove current private files, then extract the checked documents/ tree from the archive.
"${compose[@]}" run --rm --no-deps -T --entrypoint sh api -c '
set -eu
mkdir -p /app/backend/var/documents
find /app/backend/var/documents -mindepth 1 -maxdepth 1 -exec rm -rf -- {} +
tar -xzf - -C /app/backend/var
' < "$backup_dir/documents.tar.gz"
echo "Restauration terminée. Les services précédemment actifs redémarrent; vérifie /health/ready et les PDF dans l’application."
