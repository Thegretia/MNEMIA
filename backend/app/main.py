import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .db import Base, engine
from .errors import http_handler, validation_handler
from .routers import auth, dev

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)  # remplacer par Alembic dès que le schéma se stabilise
    yield


app = FastAPI(title="MNEMIA : archives des mémoires (ENSPD)", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_exception_handler(RequestValidationError, validation_handler)
app.add_exception_handler(HTTPException, http_handler)

app.include_router(auth.router)
if not settings.is_prod:
    app.include_router(dev.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}
