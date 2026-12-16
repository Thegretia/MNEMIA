"""Fabriques de données FICTIVES pour les tests de recherche (jamais de données réelles)."""

from __future__ import annotations

from datetime import date
from functools import cache
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.core.security import hash_password
from backend.db.models.catalog import Memory, MemoryParticipant, Person, Program
from backend.db.models.identity import Role, User, UserRole
from backend.db.models.ingestion import DocumentSource
from backend.db.seed import ROLE_DEFINITIONS
from backend.domain.enums import (
    AccessLevel,
    AccountStatus,
    DocumentKind,
    DocumentStatus,
    ParticipantType,
    PublicationStatus,
    ReviewStatus,
)
from backend.domain.text import normalize_text

TEST_PASSWORD = "Mnemia-test-password-2026!"


@cache
def _password_hash() -> str:
    return hash_password(TEST_PASSWORD)


def seed_roles(session: Session) -> dict[str, Role]:
    roles: dict[str, Role] = {}
    for code, name, description, _ in ROLE_DEFINITIONS:
        role = session.scalar(select(Role).where(Role.code == code))
        if role is None:
            role = Role(code=code, name=name, description=description, is_system_role=True)
            session.add(role)
        roles[code] = role
    session.flush()
    for code, _, _, parent in ROLE_DEFINITIONS:
        roles[code].parent_role = roles[parent] if parent else None
    session.flush()
    return roles


def make_user(
    session: Session,
    role_codes: tuple[str, ...] = (),
    *,
    inactive_roles: tuple[str, ...] = (),
    email: str | None = None,
    full_name: str = "Utilisateur fictif",
) -> User:
    roles = seed_roles(session)
    user = User(
        full_name=full_name,
        email=email or f"{uuid4().hex[:12]}@tests.mnemia.org",
        password_hash=_password_hash(),
        account_status=AccountStatus.ACTIVE,
    )
    session.add(user)
    session.flush()
    for code in role_codes:
        session.add(UserRole(user_id=user.id, role_id=roles[code].id, is_active=True))
    for code in inactive_roles:
        session.add(UserRole(user_id=user.id, role_id=roles[code].id, is_active=False))
    session.commit()
    session.refresh(user)
    return user


def make_program(session: Session, code: str, name: str, *, active: bool = True) -> Program:
    program = session.scalar(select(Program).where(Program.code == code))
    if program is None:
        program = Program(code=code, name=name, is_active=active)
        session.add(program)
        session.commit()
    return program


def get_or_create_person(session: Session, full_name: str, email: str | None = None) -> Person:
    normalized = normalize_text(full_name)
    person = session.scalar(select(Person).where(Person.normalized_name == normalized))
    if person is None:
        person = Person(full_name=full_name, normalized_name=normalized, email=email)
        session.add(person)
        session.flush()
    return person


def make_memory(
    session: Session,
    theme: str,
    *,
    abstract: str | None = None,
    year: int | None = None,
    program: Program | None = None,
    status: PublicationStatus = PublicationStatus.PUBLISHED,
    access: AccessLevel = AccessLevel.NORMAL,
    embargo_until: date | None = None,
    authors: tuple[str, ...] = (),
    supervisors: tuple[str, ...] = (),
    pdf: bool = False,
    uploader: User | None = None,
    commit: bool = True,
) -> Memory:
    review = ReviewStatus.NOT_REVIEWED if status == PublicationStatus.NEEDS_REVIEW else ReviewStatus.APPROVED
    memory = Memory(
        theme=theme,
        abstract=abstract,
        year=year,
        program_id=program.id if program else None,
        publication_status=status,
        access_level=access,
        embargo_until=embargo_until,
        review_status=review,
    )
    session.add(memory)
    session.flush()
    for kind, names in ((ParticipantType.AUTHOR, authors), (ParticipantType.SUPERVISOR, supervisors)):
        for position, name in enumerate(names):
            person = get_or_create_person(session, name)
            session.add(
                MemoryParticipant(
                    memory_id=memory.id, person_id=person.id, participant_type=kind, position=position
                )
            )
    if pdf:
        assert uploader is not None, "un PDF exige un utilisateur déposant"
        session.add(
            DocumentSource(
                memory_id=memory.id,
                uploaded_by_id=uploader.id,
                original_filename="fictif.pdf",
                media_type="application/pdf",
                kind=DocumentKind.MEMORY_PDF,
                status=DocumentStatus.READY,
                size_bytes=1234,
                sha256="0" * 64,
                storage_key=f"test/{uuid4().hex}",
            )
        )
    if commit:
        session.commit()
    return memory
