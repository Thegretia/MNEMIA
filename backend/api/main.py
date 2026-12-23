from fastapi import FastAPI                             # pour créer l'application
from fastapi.middleware.cors import CORSMiddleware      # pour autoriser le frontend

from backend.api.middleware.import_rate_limit import ImportIpRateLimitMiddleware
from backend.api.middleware.security_headers import SecurityHeadersMiddleware
from backend.api.routers import (       # toutes les routes
    admin,
    auth,
    chatbot,
    health,
    imports,
    memories,
    memory_access,
    memory_publication,
    memory_review,
    notifications,
    profile,
    recherche_page,                     # ma partie
    registration,
)
from backend.core.config import Settings, get_settings  # la configuration


def create_app(settings: Settings | None = None) -> FastAPI:    # construit l'application
    settings = settings or get_settings()
    # En production, la documentation interactive révélerait toute la surface de l'API.
    show_docs = settings.app_env != "production"
    application = FastAPI(
        title=settings.app_name,
        description=(
            "API du catalogue sécurisé des mémoires de l’ENSPD. "
            "La documentation interactive permet de tester la connexion et les rôles."
        ),
        version="0.1.0",
        docs_url="/docs" if show_docs else None,
        redoc_url="/redoc" if show_docs else None,
        openapi_url="/openapi.json" if show_docs else None,
    )
    application.add_middleware(ImportIpRateLimitMiddleware, settings=settings)
    application.add_middleware(SecurityHeadersMiddleware, settings=settings)
    application.add_middleware(         # règles pour le frontend
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "X-CSRF-Token",
            "Idempotency-Key",
            "Range",
            "If-Range",
        ],
        expose_headers=[
            "Retry-After",
            "X-RateLimit-Limit",
            "X-RateLimit-Remaining",
            "X-RateLimit-Reset",
            "Accept-Ranges",
            "Content-Range",
            "ETag",
            "Location",
        ],
    )
    application.include_router(health.router)
    application.include_router(auth.router, prefix="/api/v1")
    application.include_router(chatbot.router, prefix="/api/v1")
    application.include_router(registration.router, prefix="/api/v1")
    application.include_router(profile.router, prefix="/api/v1")
    application.include_router(admin.router, prefix="/api/v1")
    application.include_router(memory_access.router, prefix="/api/v1")
    application.include_router(memory_review.router, prefix="/api/v1")
    application.include_router(imports.router, prefix="/api/v1")
    application.include_router(notifications.router, prefix="/api/v1")
    application.include_router(memories.router, prefix="/api/v1")
    application.include_router(memory_publication.router, prefix="/api/v1")
    application.include_router(recherche_page.router, prefix="/api/v1")    # ma route

    @application.get("/", include_in_schema=False)
    def root() -> dict[str, str]:
        root_info = {"application": settings.app_name, "health": "/health/ready"}
        if show_docs:
            root_info["docs"] = "/docs"
        return root_info

    return application


app = create_app()
