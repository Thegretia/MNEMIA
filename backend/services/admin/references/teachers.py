"""Enseignants (BF27) : une personne (encadrant possible), liée ou non à un compte ``teacher``."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from backend.db.models.catalog import Memory, MemoryParticipant, Person
from backend.db.models.identity import User
from backend.db.models.reference import Teacher
from backend.domain.enums import ParticipantType
from backend.domain.names import normalize_person_name
from backend.schemas.admin.references import TeacherCreate, TeacherRead, TeacherUpdate
from backend.services.admin.common import AdminError, audit_and_commit, get_or_404
from backend.services.roles import effective_role_codes
from backend.services.search.visibility import is_staff, local_today, visible_memory_condition


def _supervised_counts(
    session: Session, person_ids: list[UUID], *, viewer: User | None = None
) -> dict[UUID, int]:
    if not person_ids:
        return {}
    statement = (
        select(MemoryParticipant.person_id, func.count(func.distinct(MemoryParticipant.memory_id)))
        .where(
            MemoryParticipant.person_id.in_(person_ids),
            MemoryParticipant.participant_type == ParticipantType.SUPERVISOR,
        )
        .group_by(MemoryParticipant.person_id)
    )
    if viewer is not None and not is_staff(viewer):
        statement = statement.join(Memory, Memory.id == MemoryParticipant.memory_id).where(
            visible_memory_condition(viewer, local_today())
        )
    return dict(session.execute(statement).all())


def serialize_teachers(
    session: Session, teachers: list[Teacher], *, viewer: User | None = None
) -> list[TeacherRead]:
    counts = _supervised_counts(
        session, [teacher.person_id for teacher in teachers], viewer=viewer
    )
    can_see_private = viewer is None or is_staff(viewer)
    return [
        TeacherRead(
            id=teacher.id,
            person_id=teacher.person_id,
            full_name=teacher.person.full_name,
            email=teacher.person.email if can_see_private else None,
            grade=teacher.grade,
            user_id=teacher.user_id if can_see_private else None,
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
