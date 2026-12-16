from fastapi import FastAPI                     # pour créer l'application
from backend.api.recherche_page import router   # ma route

app = FastAPI(title="MNEMIA")                   # mon application
app.include_router(router)                      # j'ajoute ma route