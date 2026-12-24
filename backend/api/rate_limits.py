"""Limites de débit par utilisateur pour les routes coûteuses (IA, OCR).

À déclarer dans le décorateur de la route : ``dependencies=[per_user_rate_limit(...)]``.
La signature de la route ne change pas et l'utilisateur connecté vient du cache de FastAPI.
"""

from typing import Annotated

from fastapi import Depends, Request

from backend.api.dependencies import CurrentUser
from backend.core.config import Settings, get_settings
from backend.services.rate_limit import enforce_rate_limit


def per_user_rate_limit(action: str, limit_setting: str, window_setting: str):
    def dependency(
        request: Request,
        user: CurrentUser,
        settings: Annotated[Settings, Depends(get_settings)],
    ) -> None:
        enforce_rate_limit(
            request,
            settings,
            action=action,
            ip_limit=None,
            subject=str(user.id),
            subject_limit=getattr(settings, limit_setting),
            window_seconds=getattr(settings, window_setting),
        )

    return Depends(dependency)
