import re
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator


def _clean(v: str) -> str:
    return re.sub(r"\s+", " ", v).strip()


class RegisterIn(BaseModel):
    profile: Literal["etudiant", "enseignant"]
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    identifier: str = Field(min_length=2, max_length=60)  # matricule ou grade
    password: str = Field(min_length=8, max_length=72)
    password_confirm: str

    @field_validator("full_name", "identifier")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = _clean(v)
        if len(v) < 2:
            raise ValueError("Valeur trop courte.")
        return v

    @field_validator("email")
    @classmethod
    def _lower(cls, v: str) -> str:
        return v.strip().lower()

    @field_validator("password")
    @classmethod
    def _strength(cls, v: str) -> str:
        if not (re.search(r"[A-Za-z]", v) and re.search(r"\d", v)):
            raise ValueError("Utilisez au moins une lettre et un chiffre.")
        return v

    @field_validator("password_confirm")
    @classmethod
    def _match(cls, v: str, info):
        if info.data.get("password") is not None and v != info.data["password"]:
            raise ValueError("Les mots de passe ne correspondent pas.")
        return v


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=72)

    @field_validator("email")
    @classmethod
    def _lower(cls, v: str) -> str:
        return v.strip().lower()


class UserOut(BaseModel):
    id: int
    full_name: str
    email: str
    profile: str
    identifier: str
    roles: list[str]
    status: str

    model_config = {"from_attributes": True}


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ConfirmOut(BaseModel):
    email: str
    profile: str
    status: str  # pending | active
