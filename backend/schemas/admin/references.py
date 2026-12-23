"""Contrats JSON des listes de référence : filières, années et enseignants (BF27).

Dans les contrats de modification, un champ absent n’est pas modifié.
"""

from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from backend.schemas.admin.text_fields import (
    CodeText,
    NameText,
    OptionalText,
    RequiredText,
)

# --- Filières ------------------------------------------------------------------------------------


class ProgramRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    is_active: bool


class ProgramCreate(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={"examples": [{"code": "SDIA", "name": "Science des données et IA"}]}
    )

    code: CodeText = Field(max_length=40)
    name: NameText = Field(max_length=160)


class ProgramUpdate(BaseModel):
    code: CodeText | None = Field(default=None, max_length=40)
    name: NameText | None = Field(default=None, max_length=160)
    is_active: bool | None = None


# --- Années --------------------------------------------------------------------------------------


class AcademicYearRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    year: int
    label: str
    is_active: bool


class AcademicYearCreate(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{"year": 2026, "label": "2025-2026"}]})

    year: int = Field(ge=1950, le=2100, description="Année de soutenance, comme `Memory.year`.")
    label: OptionalText = Field(
        default=None, max_length=40, description="Par défaut « année-1–année », ex. 2025-2026."
    )


class AcademicYearUpdate(BaseModel):
    label: RequiredText | None = Field(default=None, max_length=40)
    is_active: bool | None = None


# --- Enseignants ---------------------------------------------------------------------------------


class TeacherRead(BaseModel):
    id: UUID
    person_id: UUID
    full_name: str
    email: str | None
    grade: str | None
    user_id: UUID | None
    is_active: bool
    supervised_count: int = Field(description="Nombre de mémoires encadrés enregistrés.")


class TeacherPublicRead(BaseModel):
    """Vue minimale pour les comptes sans rôle de gestion : ni e-mail, ni compte lié, ni compteur."""

    id: UUID
    person_id: UUID
    full_name: str
    grade: str | None


class TeacherCreate(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "full_name": "Dr. Noulapeu Ngaffo Armielle",
                    "email": "enseignant@example.org",
                    "grade": "Maître de conférences",
                }
            ]
        }
    )

    full_name: NameText = Field(max_length=180)
    email: EmailStr | None = None
    grade: OptionalText = Field(default=None, max_length=120)
    user_id: UUID | None = Field(
        default=None, description="Compte applicatif de l’enseignant (rôle teacher), s’il existe."
    )
    person_id: UUID | None = Field(
        default=None,
        description="Personne déjà connue (encadrant lu sur une page de garde) à rattacher.",
    )


class TeacherUpdate(BaseModel):
    full_name: NameText | None = Field(default=None, max_length=180)
    email: EmailStr | None = None
    grade: OptionalText = Field(default=None, max_length=120)
    user_id: UUID | None = Field(default=None, description="`null` détache le compte lié.")
    is_active: bool | None = None
