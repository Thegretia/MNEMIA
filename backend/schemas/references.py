"""Contrats JSON des listes de référence : filières, années et enseignants (BF27)."""

from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from backend.schemas.admin import clean_text


def _required_text(value: str) -> str:
    cleaned = clean_text(value)
    if cleaned is None:
        raise ValueError("Ce champ ne peut pas être vide.")
    return cleaned


def _code(value: str) -> str:
    return _required_text(value).upper().replace(" ", "_")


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

    code: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=2, max_length=160)

    @field_validator("code")
    @classmethod
    def _clean_code(cls, value: str) -> str:
        return _code(value)

    @field_validator("name")
    @classmethod
    def _clean_name(cls, value: str) -> str:
        return _required_text(value)


class ProgramUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=1, max_length=40)
    name: str | None = Field(default=None, min_length=2, max_length=160)
    is_active: bool | None = None

    @field_validator("code")
    @classmethod
    def _clean_code(cls, value: str | None) -> str | None:
        return None if value is None else _code(value)

    @field_validator("name")
    @classmethod
    def _clean_name(cls, value: str | None) -> str | None:
        return None if value is None else _required_text(value)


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
    label: str | None = Field(
        default=None, max_length=40, description="Par défaut « année-1–année », ex. 2025-2026."
    )

    @field_validator("label")
    @classmethod
    def _clean_label(cls, value: str | None) -> str | None:
        return clean_text(value)


class AcademicYearUpdate(BaseModel):
    label: str | None = Field(default=None, min_length=1, max_length=40)
    is_active: bool | None = None

    @field_validator("label")
    @classmethod
    def _clean_label(cls, value: str | None) -> str | None:
        return None if value is None else _required_text(value)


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

    full_name: str = Field(min_length=2, max_length=180)
    email: EmailStr | None = None
    grade: str | None = Field(default=None, max_length=120)
    user_id: UUID | None = Field(
        default=None, description="Compte applicatif de l’enseignant (rôle teacher), s’il existe."
    )
    person_id: UUID | None = Field(
        default=None,
        description="Personne déjà connue (encadrant lu sur une page de garde) à rattacher.",
    )

    @field_validator("full_name")
    @classmethod
    def _clean_name(cls, value: str) -> str:
        return _required_text(value)

    @field_validator("grade")
    @classmethod
    def _clean_grade(cls, value: str | None) -> str | None:
        return clean_text(value)


class TeacherUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=180)
    email: EmailStr | None = None
    grade: str | None = Field(default=None, max_length=120)
    user_id: UUID | None = None
    is_active: bool | None = None

    @field_validator("full_name")
    @classmethod
    def _clean_name(cls, value: str | None) -> str | None:
        return None if value is None else _required_text(value)

    @field_validator("grade")
    @classmethod
    def _clean_grade(cls, value: str | None) -> str | None:
        return clean_text(value)
