from fastapi import HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class ApiError(HTTPException):
    """Erreur métier au format {detail: {code, message, ...extra}} lu par le front."""

    def __init__(self, status: int, code: str, message: str, **extra):
        super().__init__(status_code=status, detail={"code": code, "message": message, **extra})


_FIELD_MSG = {
    "missing": "Ce champ est obligatoire.",
    "string_too_short": "Valeur trop courte.",
    "string_too_long": "Valeur trop longue.",
    "value_error": "Valeur invalide.",
    "literal_error": "Choix invalide.",
}


async def validation_handler(_: Request, exc: RequestValidationError):
    fields: dict[str, str] = {}
    for err in exc.errors():
        loc = [str(p) for p in err["loc"] if p not in ("body", "query")]
        name = loc[-1] if loc else "_"
        msg = err.get("ctx", {}).get("reason") if err["type"] == "value_error" else None
        if msg:
            msg = str(msg).removeprefix("Value error, ")
        fields.setdefault(name, msg or _FIELD_MSG.get(err["type"], "Valeur invalide."))
    return JSONResponse(
        status_code=422,
        content={"detail": {"code": "validation_error", "message": "Certains champs sont invalides.", "fields": fields}},
    )


async def http_handler(_: Request, exc: HTTPException):
    detail = exc.detail
    if not isinstance(detail, dict):
        detail = {"code": "http_error", "message": str(detail)}
    return JSONResponse(status_code=exc.status_code, content={"detail": detail}, headers=getattr(exc, "headers", None))
