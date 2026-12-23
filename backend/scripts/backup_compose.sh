#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

project_root="$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)"
compose=(docker compose --project-directory "$project_root" -f "$project_root/docker-compose.yml")
backup_root="${MNEMIA_BACKUP_DIR:-$project_root/backend/var/backups}"
timestamp="$(date -u +%Y%m%dT%H%M%SZ)"
backup_dir="$backup_root/$timestamp"

mkdir -p -- "$backup_root"
chmod 700 -- "$backup_root"
mkdir -- "$backup_dir"
chmod 700 -- "$backup_dir"

running_services="$("${compose[@]}" ps --services --status running)"
api_was_running=false
worker_was_running=false
grep -Fxq api <<<"$running_services" && api_was_running=true || true
grep -Fxq worker <<<"$running_services" && worker_was_running=true || true

complete=false
resume_services() {
    if [[ "$api_was_running" == true ]]; then
        "${compose[@]}" start api >/dev/null || true
    fi
    if [[ "$worker_was_running" == true ]]; then
        "${compose[@]}" start worker >/dev/null || true
    fi
}
finish() {
    local result=$?
    trap - EXIT
    if [[ "$complete" != true ]]; then
        rm -rf -- "$backup_dir"
    fi
    resume_services
    exit "$result"
}
trap finish EXIT

echo "Mise en pause de l’API et du worker pour obtenir une copie cohérente..."
"${compose[@]}" stop api worker >/dev/null
"${compose[@]}" exec -T db sh -c 'pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
"${compose[@]}" exec -T db sh -c \
    'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom' \
    > "$backup_dir/postgres.dump"

# The one-off container mounts the same named volume without running migrations.
"${compose[@]}" run --rm --no-deps -T --entrypoint tar api \
    -czf - -C /app/backend/var documents > "$backup_dir/documents.tar.gz"

(
    cd -- "$backup_dir"
    sha256sum postgres.dump documents.tar.gz > SHA256SUMS
)
chmod 600 -- "$backup_dir"/*
complete=true
echo "Sauvegarde créée : $backup_dir"
echo "Les services précédemment actifs vont redémarrer. Vérifie-la avec :"
echo "  backend/scripts/verify_compose_backup.sh '$backup_dir'"
