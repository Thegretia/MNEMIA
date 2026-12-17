from uuid import UUID

from pydantic import BaseModel


class MemorySummary(BaseModel):
    id: UUID
    titre: str
    auteurs: list[str]
    annee: int | None
    filiere: str | None


class MemoryDetail(MemorySummary):
    theme: str
    encadrants: list[str]
    resume: str | None
    acces_pdf: bool
    confidentiel: bool
    sous_embargo: bool


class PageSearchResponse(BaseModel):
    statut: str
    meilleur_resultat: MemorySummary | None
    travaux_proches: list[MemorySummary]


class MemorySearchResponse(BaseModel):
    memoires: list[MemorySummary]
