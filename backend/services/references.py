"""Gestion des listes de référence (BF27) : filières, années et enseignants.

Une entrée déjà utilisée par des mémoires n’est jamais supprimée : on la désactive, ce qui la
retire des listes proposées sans casser les fiches existantes.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from backend.db.models.catalog import Memory, MemoryParticipant, Person, Program
from backend.db.models.identity import User
from backend.db.models.reference import AcademicYear, Teacher
from backend.domain.enums import ParticipantType
from backend.domain.names import normalize_person_name
from backend.schemas.references import (
    AcademicYearCreate,
    AcademicYearUpdate,
    ProgramCreate,
    ProgramUpdate,
    TeacherCreate,
    TeacherRead,
    TeacherUpdate,
)
from backend.services.admin_accounts import AdminError
from backend.services.audit import record_audit
from backend.services.roles import effective_role_codes


def _commit(session: Session, conflict_detail: str) -> None:
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise AdminError(409, conflict_detail) from exc


def _changes(payload) -> dict:
    return payload.model_dump(exclude_unset=True)


# --- Filières -----------------------------------------------------------------------------------


def list_programs(session: Session, *, include_inactive: bool = False) -> list[Program]:
    statement = select(Program).order_by(Program.name)
    if not include_inactive:
        statement = statement.where(Program.is_active.is_(True))
    return list(session.scalars(statement).all())


def get_program(session: Session, program_id: UUID) -> Program:
    program = session.get(Program, program_id)
    if program is None:
        raise AdminError(404, "Filière introuvable.")
    return program


def _ensure_program_unique(
    session: Session, *, code: str | None, name: str | None, except_id: UUID | None = None
) -> None:
    for column, value, label in ((Program.code, code, "ce code"), (Program.name, name, "ce nom")):
        if value is None:
            continue
        statement = select(Program.id).where(func.lower(column) == value.casefold())
        if except_id is not None:
            statement = statement.where(Program.id != except_id)
        if session.scalar(statement) is not None:
            raise AdminError(409, f"Une filière utilise déjà {label}.")


def create_program(session: Session, actor: User, payload: ProgramCreate) -> Program:
    _ensure_program_unique(session, code=payload.code, name=payload.name)
    program = Program(code=payload.code, name=payload.name, is_active=True)
    session.add(program)
    session.flush()
    record_audit(
        session,
        action="reference.program_created",
        actor_id=actor.id,
        target_type="program",
        target_id=program.id,
        details={"code": program.code, "name": program.name},
    )
    _commit(session, "Cette filière existe déjà.")
    return program


def update_program(
    session: Session, actor: User, program: Program, payload: ProgramUpdate
) -> Program:
    changes = {key: value for key, value in _changes(payload).items() if value is not None}
    _ensure_program_unique(
        session, code=changes.get("code"), name=changes.get("name"), except_id=program.id
    )
    for key, value in changes.items():
        setattr(program, key, value)
    record_audit(
        session,
        action="reference.program_updated",
        actor_id=actor.id,
        target_type="program",
        target_id=program.id,
        details=changes,
    )
    _commit(session, "Cette filière existe déjà.")
    return program


def delete_program(session: Session, actor: User, program: Program) -> None:
    if session.scalar(select(Memory.id).where(Memory.program_id == program.id).limit(1)):
        raise AdminError(409, "Des mémoires utilisent cette filière : désactive-la plutôt.")
    record_audit(
        session,
        action="reference.program_deleted",
        actor_id=actor.id,
        target_type="program",
        target_id=program.id,
        details={"code": program.code, "name": program.name},
    )
    session.delete(program)
    _commit(session, "La filière n’a pas pu être supprimée.")


# --- Années -------------------------------------------------------------------------------------


def list_years(session: Session, *, include_inactive: bool = False) -> list[AcademicYear]:
    statement = select(AcademicYear).order_by(AcademicYear.year.desc())
    if not include_inactive:
        statement = statement.where(AcademicYear.is_active.is_(True))
    return list(session.scalars(statement).all())


def get_year(session: Session, year_id: UUID) -> AcademicYear:
    year = session.get(AcademicYear, year_id)
    if year is None:
        raise AdminError(404, "Année introuvable.")
    return year


def create_year(session: Session, actor: User, payload: AcademicYearCreate) -> AcademicYear:
    label = payload.label or f"{payload.year - 1}-{payload.year}"
    if session.scalar(select(AcademicYear.id).where(AcademicYear.year == payload.year)):
        raise AdminError(409, "Cette année existe déjà.")
    if session.scalar(select(AcademicYear.id).where(AcademicYear.label == label)):
        raise AdminError(409, "Ce libellé est déjà utilisé.")
    year = AcademicYear(year=payload.year, label=label, is_active=True)
    session.add(year)
    session.flush()
    record_audit(
        session,
        action="reference.year_created",
        actor_id=actor.id,
        target_type="academic_year",
        target_id=year.id,
        details={"year": year.year, "label": label},
    )
    _commit(session, "Cette année existe déjà.")
    return year


def update_year(
    session: Session, actor: User, year: AcademicYear, payload: AcademicYearUpdate
) -> AcademicYear:
    changes = {key: value for key, value in _changes(payload).items() if value is not None}
    if "label" in changes and session.scalar(
        select(AcademicYear.id).where(
            AcademicYear.label == changes["label"], AcademicYear.id != year.id
        )
    ):
        raise AdminError(409, "Ce libellé est déjà utilisé.")
    for key, value in changes.items():
        setattr(year, key, value)
    record_audit(
        session,
        action="reference.year_updated",
        actor_id=actor.id,
        target_type="academic_year",
        target_id=year.id,
        details=changes,
    )
    _commit(session, "Ce libellé est déjà utilisé.")
    return year


def delete_year(session: Session, actor: User, year: AcademicYear) -> None:
    if session.scalar(select(Memory.id).where(Memory.year == year.year).limit(1)):
        raise AdminError(409, "Des mémoires portent cette année : désactive-la plutôt.")
    record_audit(
        session,
        action="reference.year_deleted",
        actor_id=actor.id,
        target_type="academic_year",
        target_id=year.id,
        details={"year": year.year, "label": year.label},
    )
    session.delete(year)
    _commit(session, "L’année n’a pas pu être supprimée.")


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
    return {person_id: count for person_id, count in rows}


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
    statement = select(Teacher).join(Person, Person.id == Teacher.person_id)
    if not include_inactive:
        statement = statement.where(Teacher.is_active.is_(True))
    if query and normalize_person_name(query):
        statement = statement.where(
            Person.normalized_name.contains(normalize_person_name(query), autoescape=True)
        )
    statement = statement.options(selectinload(Teacher.person)).order_by(Person.normalized_name)
    return list(session.scalars(statement).all())


def get_teacher(session: Session, teacher_id: UUID) -> Teacher:
    teacher = session.scalar(
        select(Teacher).where(Teacher.id == teacher_id).options(selectinload(Teacher.person))
    )
    if teacher is None:
        raise AdminError(404, "Enseignant introuvable.")
    return teacher


def _check_teacher_account(session: Session, user_id: UUID, *, except_id: UUID | None = None) -> None:
    user = session.get(User, user_id)
    if user is None:
        raise AdminError(404, "Compte introuvable.")
    if "teacher" not in effective_role_codes(user):
        raise AdminError(409, "Ce compte n’a pas le rôle enseignant.")
    statement = select(Teacher.id).where(Teacher.user_id == user_id)
    if except_id is not None:
        statement = statement.where(Teacher.id != except_id)
    if session.scalar(statement) is not None:
        raise AdminError(409, "Ce compte est déjà rattaché à un autre enseignant.")


def create_teacher(session: Session, actor: User, payload: TeacherCreate) -> Teacher:
    if payload.user_id is not None:
        _check_teacher_account(session, payload.user_id)

    normalized = normalize_person_name(payload.full_name)
    if payload.person_id is not None:
        person = session.get(Person, payload.person_id)
        if person is None:
            raise AdminError(404, "Personne introuvable.")
    else:
        # Rattache l’encadrant déjà lu sur des pages de garde plutôt que de créer un doublon.
        person = session.scalar(
            select(Person)
            .where(Person.normalized_name == normalized)
            .order_by(Person.created_at)
            .limit(1)
        )
    if person is not None and session.scalar(
        select(Teacher.id).where(Teacher.person_id == person.id)
    ):
        raise AdminError(409, "Cet enseignant figure déjà dans la liste.")
    if person is None:
        person = Person(full_name=payload.full_name, normalized_name=normalized)
        session.add(person)
    if payload.email is not None:
        person.email = str(payload.email).strip().casefold()
    session.flush()

    teacher = Teacher(
        person_id=person.id, user_id=payload.user_id, grade=payload.grade, is_active=True
    )
    session.add(teacher)
    session.flush()
    record_audit(
        session,
        action="reference.teacher_created",
        actor_id=actor.id,
        target_type="teacher",
        target_id=teacher.id,
        details={"full_name": person.full_name, "user_id": str(payload.user_id) if payload.user_id else None},
    )
    _commit(session, "Cet enseignant figure déjà dans la liste.")
    return get_teacher(session, teacher.id)


def update_teacher(
    session: Session, actor: User, teacher: Teacher, payload: TeacherUpdate
) -> Teacher:
    changes = _changes(payload)
    if changes.get("user_id") is not None:
        _check_teacher_account(session, changes["user_id"], except_id=teacher.id)
    if changes.get("full_name"):
        teacher.person.full_name = changes["full_name"]
        teacher.person.normalized_name = normalize_person_name(changes["full_name"])
    if "email" in changes:
        teacher.person.email = str(changes["email"]).strip().casefold() if changes["email"] else None
    if "grade" in changes:
        teacher.grade = changes["grade"]
    if "user_id" in changes:
        teacher.user_id = changes["user_id"]
    if changes.get("is_active") is not None:
        teacher.is_active = changes["is_active"]
    record_audit(
        session,
        action="reference.teacher_updated",
        actor_id=actor.id,
        target_type="teacher",
        target_id=teacher.id,
        details={key: str(value) if isinstance(value, UUID) else value for key, value in changes.items()},
    )
    _commit(session, "Ce compte est déjà rattaché à un autre enseignant.")
    return get_teacher(session, teacher.id)


def delete_teacher(session: Session, actor: User, teacher: Teacher) -> None:
    if session.scalar(
        select(MemoryParticipant.memory_id)
        .where(MemoryParticipant.person_id == teacher.person_id)
        .limit(1)
    ):
        raise AdminError(409, "Cet enseignant est cité dans des mémoires : désactive-le plutôt.")
    person = teacher.person
    record_audit(
        session,
        action="reference.teacher_deleted",
        actor_id=actor.id,
        target_type="teacher",
        target_id=teacher.id,
        details={"full_name": person.full_name},
    )
    session.delete(teacher)
    session.flush()
    session.delete(person)
    _commit(session, "L’enseignant n’a pas pu être supprimé.")
