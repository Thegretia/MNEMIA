"""Contrats JSON de l’administration : comptes, rôles et journal des actions sensibles."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, field_validator

from backend.domain.password_policy import PASSWORD_MAX_LENGTH


def clean_text(value: str | None) -> str | None:
    """Supprime les espaces superflus; une chaîne vide devient ``None``."""
    if value is None:
        return None
    value = " ".join(value.split())
    return value or None


StaffRoleCode = Literal["admin_staff", "administrator", "super_admin", "teacher"]
RoleCode = Literal["student", "teacher", "admin_staff", "administrator", "super_admin"]


class MessageResponse(BaseModel):
    message: str


# --- Comptes (BF25) ------------------------------------------------------------------------


class RoleAssignmentRead(BaseModel):
    code: str
    name: str
    is_active: bool
    granted_at: datetime | None
    granted_by_id: UUID | None


class AdminUserRead(BaseModel):
    id: UUID
    full_name: str
    email: EmailStr
    matricule: str | None
    grade: str | None
    account_status: str
    email_verified: bool
    is_locked: bool
    last_login_at: datetime | None
    created_at: datetime | None
    roles: list[str] = Field(description="Rôles attribués et actifs, sans héritage.")
    effective_roles: list[str] = Field(description="Rôles actifs et rôles hérités.")
    role_assignments: list[RoleAssignmentRead]


class AdminUserPage(BaseModel):
    items: list[AdminUserRead]
    total: int
    page: int
    page_size: int


class StaffAccountCreate(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "full_name": "Mireille Ekambi",
                    "email": "secretariat@example.org",
                    "password": "Secretariat2026",
                    "grade": "Secrétaire du département",
                    "roles": ["admin_staff"],
                }
            ]
        }
    )

    full_name: str = Field(min_length=2, max_length=180)
    email: EmailStr
    password: SecretStr = Field(
        min_length=1,
        max_length=PASSWORD_MAX_LENGTH,
        description="Mot de passe initial : au moins 10 caractères, une lettre et un chiffre.",
    )
    matricule: str | None = Field(default=None, max_length=80)
    grade: str | None = Field(default=None, max_length=120)
    roles: list[StaffRoleCode] = Field(
        default_factory=lambda: ["admin_staff"],
        min_length=1,
        description="Au moins un rôle de personnel (admin_staff, administrator ou super_admin).",
    )

    @field_validator("full_name")
    @classmethod
    def _full_name(cls, value: str) -> str:
        cleaned = clean_text(value)
        if cleaned is None or len(cleaned) < 2:
            raise ValueError("Le nom complet doit contenir au moins 2 caractères.")
        return cleaned

    @field_validator("matricule", "grade")
    @classmethod
    def _optional(cls, value: str | None) -> str | None:
        return clean_text(value)

    @field_validator("roles")
    @classmethod
    def _staff_role_required(cls, value: list[str]) -> list[str]:
        unique = list(dict.fromkeys(value))
        if not {"admin_staff", "administrator", "super_admin"}.intersection(unique):
            raise ValueError("Un compte du personnel doit avoir un rôle de personnel.")
        return unique


class AccountStatusChange(BaseModel):
    reason: str | None = Field(
        default=None, max_length=500, description="Motif conservé dans le journal."
    )

    @field_validator("reason")
    @classmethod
    def _reason(cls, value: str | None) -> str | None:
        return clean_text(value)


# --- Rôles (BF26) --------------------------------------------------------------------------


class RoleGrant(BaseModel):
    role_code: RoleCode


# --- Journal (BF28) ------------------------------------------------------------------------


class AuditLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: datetime
    actor_id: UUID | None
    actor_email: str | None
    actor_name: str | None
    action: str
    target_type: str | None
    target_id: str | None
    outcome: str
    details: dict[str, Any]
    request_id: str | None


class AuditLogPage(BaseModel):
    items: list[AuditLogRead]
    total: int
    page: int
    page_size: int
