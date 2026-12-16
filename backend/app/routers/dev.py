"""Routes d'aide au développement. Montées uniquement si ENV != prod."""
from fastapi import APIRouter

from ..mailer import OUTBOX

router = APIRouter(prefix="/api/dev", tags=["dev"])


@router.get("/outbox")
def outbox():
    return OUTBOX
