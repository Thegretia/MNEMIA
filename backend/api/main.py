from fastapi import FastAPI, Request                    # pour créer l'application
from fastapi.middleware.cors import CORSMiddleware      # pour autoriser le frontend
from fastapi.responses import JSONResponse

from backend.api.routers import (       # toutes les routes
    admin,
    auth,
    documents,                          # stockage privé des PDF
    health,
    memories,
    memory_access,
    memory_publication,
    memory_review,
    profile,
    recherche_page,                     # ma partie
    registration,
)
from backend.core.config import Settings, get_settings  # la configuration
from backend.services.documents import DocumentServiceError


def create_app(settings: Settings | None = None) -> FastAPI:    # construit l'application
    settings = settings or get_settings()
    application = FastAPI(
        title=settings.app_name,
        description=(
            "API du catalogue sécurisé des mémoires de l’ENSPD. "
            "La documentation interactive permet de tester la connexion et les rôles."
        ),
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )
    application.add_middleware(         # règles pour le frontend
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-CSRF-Token", "X-Request-ID", "Range"],
        # PDF.js a besoin de lire ces en-têtes pour charger un PDF par morceaux.
        expose_headers=["Accept-Ranges", "Content-Range", "Content-Length", "Content-Disposition"],
    )

    @application.exception_handler(DocumentServiceError)
    def document_error_handler(_: Request, exc: DocumentServiceError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            # Même format d'erreur que la recherche : {"detail": {"code", "message"}}.
            content={"detail": {"code": exc.code, "message": exc.message}},
            headers={"Cache-Control": "no-store"},
        )
    application.include_router(health.router)
    application.include_router(auth.router, prefix="/api/v1")
    application.include_router(registration.router, prefix="/api/v1")
    application.include_router(profile.router, prefix="/api/v1")
    application.include_router(admin.router, prefix="/api/v1")
    application.include_router(memory_access.router, prefix="/api/v1")
    application.include_router(memory_review.router, prefix="/api/v1")
    application.include_router(memories.router, prefix="/api/v1")
    application.include_router(memory_publication.router, prefix="/api/v1")
    application.include_router(recherche_page.router, prefix="/api/v1")    # ma route
    application.include_router(documents.router, prefix="/api/v1")         # stockage privé des PDF

    @application.get("/", include_in_schema=False)
    def root() -> dict[str, str]:
        return {"application": settings.app_name, "docs": "/docs", "health": "/health/ready"}

    return application


app = create_app()