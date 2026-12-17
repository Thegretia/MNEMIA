"""Contrats JSON : inscription, confirmation d’adresse, mot de passe et profil."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    SecretStr,
    field_validator,
    model_validator,
)

from backend.domain.password_policy import (
    PASSWORD_MAX_LENGTH,
    ensure_strong_password,
)


def _clean_optional(value: str | None) -> str | None:
    if value is None:
        return None
    value = " ".join(value.split())
    return value or None


def _clean_name(value: str) -> str:
    value = " ".join(value.split())
    if len(value) < 2:
        raise ValueError("Le nom complet doit contenir au moins 2 caractères.")
    return value


PasswordField = Field(
    min_length=1,
    max_length=PASSWORD_MAX_LENGTH,
    description="Au moins 10 caractères, avec au moins une lettre et un chiffre.",
)


class MessageResponse(BaseModel):
    message: str


# --- Inscription (BF01) ------------------------------------------------------------------


class RegistrationRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "profile_type": "student",
                    "full_name": "Awa Ngono",
                    "email": "awa.ngono@example.org",
                    "password": "MotDePasse2026",
                    "matricule": "21ENSPD0042",
                },
                {
                    "profile_type": "teacher",
                    "full_name": "Paul Mbarga",
                    "email": "paul.mbarga@example.org",
                    "password": "MotDePasse2026",
                    "grade": "Maître de conférences",
                },
            ]
        }
    )

    profile_type: Literal["student", "teacher"] = Field(
        description="« student » (étudiant, matricule requis) ou « teacher » (enseignant, grade requis)."
    )
    full_name: str = Field(max_length=180)
    email: EmailStr
    password: SecretStr = PasswordField
    matricule: str | None = Field(default=None, max_length=80)
    grade: str | None = Field(
        default=None,
        max_length=120,
        description=(
            "Rang académique de l’enseignant, obligatoire si profile_type vaut `teacher`. "
            "Saisir le libellé officiel utilisé par l’ENSPD. Exemples indicatifs : "
            "Assistant, Maître-assistant, Maître de conférences, Professeur titulaire. "
            "Le champ reste libre : ces exemples ne forment pas une liste fermée."
        ),
        examples=[
            "Assistant",
            "Maître-assistant",
            "Maître de conférences",
            "Professeur titulaire",
        ],
    )

    _name = field_validator("full_name")(_clean_name)
    _optional = field_validator("matricule", "grade")(_clean_optional)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return str(value).strip().casefold()

    @model_validator(mode="after")
    def check_profile(self) -> "RegistrationRequest":
        if self.profile_type == "student":
            if not self.matricule:
                raise ValueError("Le matricule est obligatoire pour un étudiant.")
            self.grade = None
        elif not self.grade:
            raise ValueError("Le grade est obligatoire pour un enseignant.")
        ensure_strong_password(self.password.get_secret_value(), email=self.email)
        return self


class RegistrationResponse(BaseModel):
    id: UUID
    email: EmailStr
    profile_type: Literal["student", "teacher"]
    account_status: str
    message: str


# --- Confirmation d’adresse (BF02) -----------------------------------------------------


class EmailConfirmationRequest(BaseModel):
    token: str = Field(min_length=10, max_length=2048, description="Jeton reçu par e-mail.")


class EmailConfirmationResponse(BaseModel):
    email: EmailStr
    email_verified_at: datetime
    account_status: str
    message: str


class EmailOnlyRequest(BaseModel):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return str(value).strip().casefold()


# --- Mot de passe oublié (BF03) -----------------------------------------------------------


class PasswordResetRequest(BaseModel):
    token: str = Field(min_length=10, max_length=2048, description="Jeton reçu par e-mail.")
    new_password: SecretStr = PasswordField

    @model_validator(mode="after")
    def check_password(self) -> "PasswordResetRequest":
        ensure_strong_password(self.new_password.get_secret_value())
        return self


# --- Profil et changement de mot de passe (BF05) --------------------------------------------


class ProfileRead(BaseModel):
    id: UUID
    full_name: str
    email: EmailStr
    matricule: str | None
    grade: str | None
    account_status: str
    email_verified_at: datetime | None
    last_login_at: datetime | None
    created_at: datetime
    roles: list[str]


class ProfileUpdate(BaseModel):
    """Seuls les champs envoyés sont modifiés; envoyer null ou "" efface matricule/grade.

    L’adresse électronique sert d’identifiant de connexion : elle n’est pas modifiable ici.
    """

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={"examples": [{"full_name": "Awa Ngono Épse Bella"}]},
    )

    full_name: str | None = Field(default=None, max_length=180)
    matricule: str | None = Field(default=None, max_length=80)
    grade: str | None = Field(default=None, max_length=120)

    _optional = field_validator("matricule", "grade")(_clean_optional)

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("Le nom complet ne peut pas être vide.")
        return _clean_name(value)


class PasswordChangeRequest(BaseModel):
    current_password: SecretStr = Field(min_length=1, max_length=256)
    new_password: SecretStr = PasswordField

    @model_validator(mode="after")
    def check_password(self) -> "PasswordChangeRequest":
        new = self.new_password.get_secret_value()
        ensure_strong_password(new)
        if new == self.current_password.get_secret_value():
            raise ValueError("Le nouveau mot de passe doit être différent de l’actuel.")
        return self
