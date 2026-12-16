"""Gestion des listes de référence (BF27) : filières, années et enseignants.

Une entrée déjà utilisée par des mémoires n’est jamais supprimée : on la désactive, ce qui la
retire des listes proposées sans casser les fiches existantes.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from backend.db.models.catalog import Memory, MemoryParticipant, Person, Program
from backend.db.models.identity import User
from backend.db.models.reference import AcademicYear, Teacher
from backend.domain.enums import ParticipantType
from backend.domain.names import normalize_person_name
from backend.schemas.admin.references import (
    AcademicYearCreate,
    AcademicYearUpdate,
    ProgramCreate,
    ProgramUpdate,
    TeacherCreate,
    TeacherRead,
    TeacherUpdate,
)
from backend.services.admin.common import AdminError, audit_and_commit, get_or_404
from backend.services.roles import effective_role_codes


def _set_changes(payload) -> dict[str, Any]:
    """Champs envoyés et non nuls : ``null`` ne vaut jamais effacement pour ces champs."""
    return {key: value for key, value in payload.model_dump(exclude_unset=True).items() if value is not None}


def _ensure_unused(session: Session, condition, detail: str) -> None:
    if session.scalar(select(Memory.id).where(condition).limit(1)) is not None:
        raise AdminError(409, detail)


def _ensure_unique(
    session: Session, column, value: str | None, detail: str, *, except_id: UUID | None = None
) -> None:
    """Refuse une valeur déjà prise, sans tenir compte de la casse."""
    if value is None:
        return
    statement = select(column.class_.id).where(func.lower(column) == value.casefold())
    if except_id is not None:
        statement = statement.where(column.class_.id != except_id)
    if session.scalar(statement) is not None:
        raise AdminError(409, detail)


def _list(session: Session, model, *, order_by, include_inactive: bool) -> list:
    statement = select(model).order_by(order_by)
    if not include_inactive:
        statement = statement.where(model.is_active.is_(True))
    return list(session.scalars(statement).all())


# --- Filières -----------------------------------------------------------------------------------


def list_programs(session: Session, *, include_inactive: bool = False) -> list[Program]:
    return _list(session, Program, order_by=Program.name, include_inactive=include_inactive)


def get_program(session: Session, program_id: UUID) -> Program:
    return get_or_404(session, Program, program_id, "Filière introuvable.")


def _ensure_program_unique(
    session: Session, code: str | None, name: str | None, except_id: UUID | None = None
) -> None:
    _ensure_unique(session, Program.code, code, "Une filière utilise déjà ce code.", except_id=except_id)
    _ensure_unique(session, Program.name, name, "Une filière utilise déjà ce nom.", except_id=except_id)


def create_program(session: Session, actor: User, payload: ProgramCreate) -> Program:
    _ensure_program_unique(session, payload.code, payload.name)
    program = Program(code=payload.code, name=payload.name, is_active=True)
    session.add(program)
    session.flush()
    audit_and_commit(
        session,
        actor,
        action="reference.program_created",
        target_type="program",
        target_id=program.id,
        conflict_detail="Cette filière existe déjà.",
        details={"code": program.code, "name": program.name},
    )
    return program


def update_program(
    session: Session, actor: User, program: Program, payload: ProgramUpdate
) -> Program:
    changes = _set_changes(payload)
    _ensure_program_unique(session, changes.get("code"), changes.get("name"), program.id)
    for key, value in changes.items():
        setattr(program, key, value)
    audit_and_commit(
        session,
        actor,
        action="reference.program_updated",
        target_type="program",
        target_id=program.id,
        conflict_detail="Cette filière existe déjà.",
        details=changes,
    )
    return program


def delete_program(session: Session, actor: User, program: Program) -> None:
    _ensure_unused(
        session,
        Memory.program_id == program.id,
        "Des mémoires utilisent cette filière : désactive-la plutôt.",
    )
    session.delete(program)
    audit_and_commit(
        session,
        actor,
        action="reference.program_deleted",
        target_type="program",
        target_id=program.id,
        conflict_detail="La filière n’a pas pu être supprimée.",
        details={"code": program.code, "name": program.name},
    )


# --- Années -------------------------------------------------------------------------------------


def list_years(session: Session, *, include_inactive: bool = False) -> list[AcademicYear]:
    return _list(
        session, AcademicYear, order_by=AcademicYear.year.desc(), include_inactive=include_inactive
    )


def get_year(session: Session, year_id: UUID) -> AcademicYear:
    return get_or_404(session, AcademicYear, year_id, "Année introuvable.")


def _ensure_label_free(session: Session, label: str | None, except_id: UUID | None = None) -> None:
    _ensure_unique(
        session, AcademicYear.label, label, "Ce libellé est déjà utilisé.", except_id=except_id
    )


def create_year(session: Session, actor: User, payload: AcademicYearCreate) -> AcademicYear:
    label = payload.label or f"{payload.year - 1}-{payload.year}"
    if session.scalar(select(AcademicYear.id).where(AcademicYear.year == payload.year)):
        raise AdminError(409, "Cette année existe déjà.")
    _ensure_label_free(session, label)
    year = AcademicYear(year=payload.year, label=label, is_active=True)
    session.add(year)
    session.flush()
    audit_and_commit(
        session,
        actor,
        action="reference.year_created",
        target_type="academic_year",
        target_id=year.id,
        conflict_detail="Cette année existe déjà.",
        details={"year": year.year, "label": label},
    )
    return year


def update_year(
    session: Session, actor: User, year: AcademicYear, payload: AcademicYearUpdate
) -> AcademicYear:
    changes = _set_changes(payload)
    _ensure_label_free(session, changes.get("label"), year.id)
    for key, value in changes.items():
        setattr(year, key, value)
    audit_and_commit(
        session,
        actor,
        action="reference.year_updated",
        target_type="academic_year",
        target_id=year.id,
        conflict_detail="Ce libellé est déjà utilisé.",
        details=changes,
    )
    return year


def delete_year(session: Session, actor: User, year: AcademicYear) -> None:
    _ensure_unused(
        session, Memory.year == year.year, "Des mémoires portent cette année : désactive-la plutôt."
    )
    session.delete(year)
    audit_and_commit(
        session,
        actor,
        action="reference.year_deleted",
        target_type="academic_year",
        target_id=year.id,
        conflict_detail="L’année n’a pas pu être supprimée.",
        details={"year": year.year, "label": year.label},
    )


# --- Enseignants --------------------------------------------------------------------------------


def _supervised_counts(session: Session, person_ids: list[UUID]) -> dict[UUID, int]:
    if not person_ids:
        return {}
    rows = session.execute(
        select(MemoryParticipant.person_id, func.count(func.distinct(MemoryParticipant.memory_id)))
        .where(
            MemoryParticipant.person_id.in_(person_ids),
            MemoryParticipant.participant_type == ParticipantType.SUPERVISOR,
        )
        .group_by(MemoryParticipant.person_id)
    ).all()
    return dict(rows)


def serialize_teachers(session: Session, teachers: list[Teacher]) -> list[TeacherRead]:
    counts = _supervised_counts(session, [teacher.person_id for teacher in teachers])
    return [
        TeacherRead(
            id=teacher.id,
            person_id=teacher.person_id,
            full_name=teacher.person.full_name,
            email=teacher.person.email,
            grade=teacher.grade,
            user_id=teacher.user_id,
            is_active=teacher.is_active,
            supervised_count=counts.get(teacher.person_id, 0),
        )
        for teacher in teachers
    ]


def list_teachers(
    session: Session, *, include_inactive: bool = False, query: str | None = None
) -> list[Teacher]:
    statement = (
        select(Teacher)
        .join(Person, Person.id == Teacher.person_id)
        .options(selectinload(Teacher.person))
        .order_by(Person.normalized_name)
    )
    if not include_inactive:
        statement = statement.where(Teacher.is_active.is_(True))
    normalized_query = normalize_person_name(query or "")
    if normalized_query:
        statement = statement.where(
            Person.normalized_name.contains(normalized_query, autoescape=True)
        )
    return list(session.scalars(statement).all())


def get_teacher(session: Session, teacher_id: UUID) -> Teacher:
    teacher = session.scalar(
        select(Teacher).where(Teacher.id == teacher_id).options(selectinload(Teacher.person))
    )
    if teacher is None:
        raise AdminError(404, "Enseignant introuvable.")
    return teacher


def _check_teacher_account(
    session: Session, user_id: UUID, *, except_id: UUID | None = None
) -> None:
    user = get_or_404(session, User, user_id, "Compte introuvable.")
    if "teacher" not in effective_role_codes(user):
        raise AdminError(409, "Ce compte n’a pas le rôle enseignant.")
    statement = select(Teacher.id).where(Teacher.user_id == user_id)
    if except_id is not None:
        statement = statement.where(Teacher.id != except_id)
    if session.scalar(statement) is not None:
        raise AdminError(409, "Ce compte est déjà rattaché à un autre enseignant.")


def _normalized_email(email: str | None) -> str | None:
    return str(email).strip().casefold() if email else None


def _find_or_create_person(session: Session, payload: TeacherCreate) -> Person:
    """Rattache l’encadrant déjà lu sur des pages de garde plutôt que de créer un doublon."""
    if payload.person_id is not None:
        person = get_or_404(session, Person, payload.person_id, "Personne introuvable.")
    else:
        normalized = normalize_person_name(payload.full_name)
        person = session.scalar(
            select(Person)
            .where(Person.normalized_name == normalized)
            .order_by(Person.created_at)
            .limit(1)
        )
        if person is None:
            person = Person(full_name=payload.full_name, normalized_name=normalized)
            session.add(person)
            session.flush()
            return person
    if session.scalar(select(Teacher.id).where(Teacher.person_id == person.id)):
        raise AdminError(409, "Cet enseignant figure déjà dans la liste.")
    return person


def create_teacher(session: Session, actor: User, payload: TeacherCreate) -> Teacher:
    if payload.user_id is not None:
        _check_teacher_account(session, payload.user_id)
    person = _find_or_create_person(session, payload)
    if payload.email is not None:
        person.email = _normalized_email(payload.email)

    teacher = Teacher(
        person_id=person.id, user_id=payload.user_id, grade=payload.grade, is_active=True
    )
    session.add(teacher)
    session.flush()
    audit_and_commit(
        session,
        actor,
        action="reference.teacher_created",
        target_type="teacher",
        target_id=teacher.id,
        conflict_detail="Cet enseignant figure déjà dans la liste.",
        details={"full_name": person.full_name, "user_id": payload.user_id},
    )
    return get_teacher(session, teacher.id)


def update_teacher(
    session: Session, actor: User, teacher: Teacher, payload: TeacherUpdate
) -> Teacher:
    # Ici, ``null`` a un sens pour email, grade et user_id : il efface la valeur.
    changes = payload.model_dump(exclude_unset=True)
    if changes.get("user_id") is not None:
        _check_teacher_account(session, changes["user_id"], except_id=teacher.id)
    if changes.get("full_name"):
        teacher.person.full_name = changes["full_name"]
        teacher.person.normalized_name = normalize_person_name(changes["full_name"])
    if "email" in changes:
        teacher.person.email = _normalized_email(changes["email"])
    for key in ("grade", "user_id"):
        if key in changes:
            setattr(teacher, key, changes[key])
    if changes.get("is_active") is not None:
        teacher.is_active = changes["is_active"]
    audit_and_commit(
        session,
        actor,
        action="reference.teacher_updated",
        target_type="teacher",
        target_id=teacher.id,
        conflict_detail="Ce compte est déjà rattaché à un autre enseignant.",
        details=changes,
    )
    return get_teacher(session, teacher.id)


def delete_teacher(session: Session, actor: User, teacher: Teacher) -> None:
    if session.scalar(
        select(MemoryParticipant.memory_id)
        .where(MemoryParticipant.person_id == teacher.person_id)
        .limit(1)
    ):
        raise AdminError(409, "Cet enseignant est cité dans des mémoires : désactive-le plutôt.")
    person = teacher.person
    teacher_id, full_name = teacher.id, person.full_name
    session.delete(teacher)
    session.flush()
    session.delete(person)
    audit_and_commit(
        session,
        actor,
        action="reference.teacher_deleted",
        target_type="teacher",
        target_id=teacher_id,
        conflict_detail="L’enseignant n’a pas pu être supprimé.",
        details={"full_name": full_name},
    )
