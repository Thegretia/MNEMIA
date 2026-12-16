from fastapi import FastAPI                             # pour créer l'application
from fastapi.middleware.cors import CORSMiddleware      # pour autoriser le frontend

from backend.api.routers import admin, auth, health, recherche_page     # CHANGÉ : j'ajoute recherche_page
from backend.core.config import Settings, get_settings  # la configuration


def create_app(settings: Settings | None = None) -> FastAPI:    # construit l'application
    settings = settings or get_settings()                       # configuration par défaut
    application = FastAPI(                                      # crée l'application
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
    application.add_middleware(                                 # règles pour le frontend
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-CSRF-Token"],
    )
    application.include_router(health.router)                   # route de santé
    application.include_router(auth.router, prefix="/api/v1")   # connexion
    application.include_router(admin.router, prefix="/api/v1")  # administration
    application.include_router(recherche_page.router, prefix="/api/v1")     # CHANGÉ : ma route

    @application.get("/", include_in_schema=False)              # page d'accueil
    def root() -> dict[str, str]:
        return {"application": settings.app_name, "docs": "/docs", "health": "/health/ready"}

    return application


app = create_app()                                              # l'application lancée par uvicorn