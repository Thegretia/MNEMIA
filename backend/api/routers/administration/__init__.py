"""Routes d’administration : comptes et rôles, listes de référence, statistiques, journal.

``router`` regroupe les sous-routeurs; chacun garde son propre préfixe
(/admin, /references, /stats). Il est rattaché au routeur ``admin`` existant.
"""

from fastapi import APIRouter

from backend.api.routers.administration import accounts, journal, references, stats


router = APIRouter()
router.include_router(accounts.router)
router.include_router(journal.router)
router.include_router(references.router)
router.include_router(stats.router)
