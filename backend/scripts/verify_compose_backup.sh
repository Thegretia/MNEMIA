#!/usr/bin/env bash
set -Eeuo pipefail

if [[ $# -ne 1 ]]; then
    echo "Usage : $0 <dossier-de-sauvegarde>" >&2
    exit 2
fi
backup_dir="$(CDPATH= cd -- "$1" && pwd)"
project_root="$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)"
compose=(docker compose --project-directory "$project_root" -f "$project_root/docker-compose.yml")

for required_file in postgres.dump documents.tar.gz SHA256SUMS; do
    if [[ ! -s "$backup_dir/$required_file" ]]; then
        echo "Fichier absent ou vide : $backup_dir/$required_file" >&2
        exit 1
    fi
done
(
    cd -- "$backup_dir"
    sha256sum --check SHA256SUMS
)

temporary_dir="$(mktemp -d "${TMPDIR:-/tmp}/mnemia-restore-check.XXXXXX")"
scratch_db="mnemia_verify_$(date +%s)_$$"
scratch_created=false
cleanup() {
    local result=$?
    trap - EXIT
    if [[ "$scratch_created" == true ]]; then
        "${compose[@]}" exec -T db sh -c \
            'dropdb --if-exists --force -U "$POSTGRES_USER" "$1"' sh "$scratch_db" >/dev/null 2>&1 || true
    fi
    rm -rf -- "$temporary_dir"
    exit "$result"
}
trap cleanup EXIT

# Restore to an isolated throwaway database. The live database and document volume stay untouched.
"${compose[@]}" exec -T db sh -c \
    'createdb -U "$POSTGRES_USER" -T template0 "$1"' sh "$scratch_db"
scratch_created=true
"${compose[@]}" exec -T db sh -c \
    'pg_restore --exit-on-error --no-owner --no-acl -U "$POSTGRES_USER" -d "$1" -' \
    sh "$scratch_db" < "$backup_dir/postgres.dump"

table_count="$("${compose[@]}" exec -T db sh -c \
    'psql -U "$POSTGRES_USER" -d "$1" -Atc "SELECT count(*) FROM information_schema.tables WHERE table_schema = '\''public'\'' AND table_type = '\''BASE TABLE'\''"' \
    sh "$scratch_db" | tr -d '\r')"
if [[ ! "$table_count" =~ ^[0-9]+$ ]] || (( table_count == 0 )); then
    echo "La restauration de contrôle ne contient aucune table publique." >&2
    exit 1
fi

# Avant toute extraction : l'archive ne doit contenir que documents/..., sans chemin absolu, sans « .. »,
# et sans lien (symbolique ou physique) qui pourrait pointer hors du dossier.
archive_listing="$(tar -tvzf "$backup_dir/documents.tar.gz")"
archive_names="$(tar -tzf "$backup_dir/documents.tar.gz")"
if grep -Eq '(^/|(^|/)\.\.(/|$))' <<<"$archive_names" || grep -Evq '^documents(/|$)' <<<"$archive_names"; then
    echo "L’archive contient un chemin hors de documents/ : extraction refusée." >&2
    exit 1
fi
if grep -Eq '^[lh]' <<<"$archive_listing"; then
    echo "L’archive contient un lien : extraction refusée." >&2
    exit 1
fi
tar -xzf "$backup_dir/documents.tar.gz" --no-same-owner --no-same-permissions -C "$temporary_dir"
if [[ ! -d "$temporary_dir/documents" ]]; then
    echo "L’archive ne contient pas le dossier documents/." >&2
    exit 1
fi
file_count="$(find "$temporary_dir/documents" -type f -print | wc -l | tr -d ' ')"
echo "Vérification réussie : sommes SHA-256 valides, restauration PostgreSQL lisible ($table_count tables), archive des documents extractible ($file_count fichier(s))."
