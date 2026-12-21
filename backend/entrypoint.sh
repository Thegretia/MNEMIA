#!/bin/sh
set -eu

if [ "${MNEMIA_SKIP_STARTUP_INIT:-false}" != "true" ]; then
    echo "Application des migrations Alembic..."
    alembic -c /app/backend/alembic.ini upgrade head

    echo "Création/vérification des rôles et du super administrateur..."
    python -m backend.db.seed
fi

exec "$@"
