#!/bin/sh
set -eu

echo "Application des migrations Alembic..."
alembic -c /app/backend/alembic.ini upgrade head

echo "Création/vérification des rôles et du super administrateur..."
python -m backend.db.seed

exec uvicorn backend.api.main:app --host 0.0.0.0 --port 8000
