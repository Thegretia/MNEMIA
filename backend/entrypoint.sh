#!/bin/sh
set -eu

if [ "${MNEMIA_SKIP_STARTUP_INIT:-false}" != "true" ]; then
    # Migrations et seeding sous verrou PostgreSQL : plusieurs réplicas peuvent démarrer ensemble.
    python -m backend.db.startup

    # Entretien des imports (jobs perdus, PDF rejetés) : un échec ne doit pas empêcher le démarrage.
    python -m backend.services.imports.maintenance || echo "Entretien des imports ignoré (voir l'erreur ci-dessus)."
fi

exec "$@"
