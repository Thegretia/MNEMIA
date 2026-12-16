"""Listes de référence : lecture pour tout utilisateur connecté, écriture pour l’administrateur."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.api.dependencies import CurrentUser, require_roles
from backend.db.models.identity import User
from backend.db.models.reference import AcademicYear
from backend.db.models.catalog import Program
from backend.db.session import get_db
from backend.schemas.references import (
    AcademicYearCreate,
    AcademicYearRead,
    AcademicYearUpdate,
    ProgramCreate,
    ProgramRead,
    ProgramUpdate,
    TeacherCreate,
    TeacherRead,
    TeacherUpdate,
)
from backend.services import references
from backend.services.admin_accounts import AdminError


router = APIRouter(prefix="/references", tags=["Listes de référence"])
AdminUser = Annotated[User, Depends(require_roles("administrator", "super_admin"))]
DbSession = Annotated[Session, Depends(get_db)]
IncludeInactive = Annotated[
    bool, Query(description="Inclure les entrées désactivées (gestion de la liste).")
]

WRITE_ERRORS = {
    401: {"description": "Session absente ou expirée."},
    403: {"description": "Réservé à l’administrateur, ou jeton CSRF invalide."},
    404: {"description": "Entrée introuvable."},
    409: {"description": "Doublon, ou entrée encore utilisée par des mémoires."},
}


def _call(function, *args, **kwargs):
    try:
        return function(*args, **kwargs)
    except AdminError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


# --- Filières -----------------------------------------------------------------------------------


@router.get("/programs", response_model=list[ProgramRead], summary="Lister les filières")
def list_programs(
    _: CurrentUser, session: DbSession, include_inactive: IncludeInactive = False
) -> list[Program]:
    return references.list_programs(session, include_inactive=include_inactive)


@router.post(
    "/programs",
    response_model=ProgramRead,
    status_code=status.HTTP_201_CREATED,
    summary="Ajouter une filière",
    responses=WRITE_ERRORS,
)
def create_program(payload: ProgramCreate, actor: AdminUser, session: DbSession) -> Program:
    return _call(references.create_program, session, actor, payload)


@router.patch(
    "/programs/{program_id}",
    response_model=ProgramRead,
    summary="Modifier, désactiver ou réactiver une filière",
    responses=WRITE_ERRORS,
)
def update_program(
    program_id: UUID, payload: ProgramUpdate, actor: AdminUser, session: DbSession
) -> Program:
    program = _call(references.get_program, session, program_id)
    return _call(references.update_program, session, actor, program, payload)


@router.delete(
    "/programs/{program_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Supprimer une filière inutilisée",
    responses=WRITE_ERRORS,
)
def delete_program(program_id: UUID, actor: AdminUser, session: DbSession) -> None:
    program = _call(references.get_program, session, program_id)
    _call(references.delete_program, session, actor, program)


# --- Années -------------------------------------------------------------------------------------


@router.get("/years", response_model=list[AcademicYearRead], summary="Lister les années")
def list_years(
    _: CurrentUser, session: DbSession, include_inactive: IncludeInactive = False
) -> list[AcademicYear]:
    return references.list_years(session, include_inactive=include_inactive)


@router.post(
    "/years",
    response_model=AcademicYearRead,
    status_code=status.HTTP_201_CREATED,
    summary="Ajouter une année",
    responses=WRITE_ERRORS,
)
def create_year(payload: AcademicYearCreate, actor: AdminUser, session: DbSession) -> AcademicYear:
    return _call(references.create_year, session, actor, payload)


@router.patch(
    "/years/{year_id}",
    response_model=AcademicYearRead,
    summary="Modifier, désactiver ou réactiver une année",
    responses=WRITE_ERRORS,
)
def update_year(
    year_id: UUID, payload: AcademicYearUpdate, actor: AdminUser, session: DbSession
) -> AcademicYear:
    year = _call(references.get_year, session, year_id)
    return _call(references.update_year, session, actor, year, payload)


@router.delete(
    "/years/{year_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Supprimer une année inutilisée",
    responses=WRITE_ERRORS,
)
def delete_year(year_id: UUID, actor: AdminUser, session: DbSession) -> None:
    year = _call(references.get_year, session, year_id)
    _call(references.delete_year, session, actor, year)


# --- Enseignants --------------------------------------------------------------------------------


@router.get("/teachers", response_model=list[TeacherRead], summary="Lister les enseignants")
def list_teachers(
    _: CurrentUser,
    session: DbSession,
    include_inactive: IncludeInactive = False,
    q: Annotated[str | None, Query(max_length=120, description="Recherche sur le nom.")] = None,
) -> list[TeacherRead]:
    teachers = references.list_teachers(session, include_inactive=include_inactive, query=q)
    return references.serialize_teachers(session, teachers)


@router.post(
    "/teachers",
    response_model=TeacherRead,
    status_code=status.HTTP_201_CREATED,
    summary="Ajouter un enseignant",
    description=(
        "Rattache une personne déjà connue (même nom normalisé ou `person_id`) ou en crée une. "
        "`user_id` lie l’enseignant à son compte (rôle teacher) pour « mes encadrements »."
    ),
    responses=WRITE_ERRORS,
)
def create_teacher(payload: TeacherCreate, actor: AdminUser, session: DbSession) -> TeacherRead:
    teacher = _call(references.create_teacher, session, actor, payload)
    return references.serialize_teachers(session, [teacher])[0]


@router.patch(
    "/teachers/{teacher_id}",
    response_model=TeacherRead,
    summary="Modifier, désactiver ou réactiver un enseignant",
    description="Envoyer `user_id: null` détache le compte lié.",
    responses=WRITE_ERRORS,
)
def update_teacher(
    teacher_id: UUID, payload: TeacherUpdate, actor: AdminUser, session: DbSession
) -> TeacherRead:
    teacher = _call(references.get_teacher, session, teacher_id)
    teacher = _call(references.update_teacher, session, actor, teacher, payload)
    return references.serialize_teachers(session, [teacher])[0]


@router.delete(
    "/teachers/{teacher_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Supprimer un enseignant jamais cité",
    responses=WRITE_ERRORS,
)
def delete_teacher(teacher_id: UUID, actor: AdminUser, session: DbSession) -> None:
    teacher = _call(references.get_teacher, session, teacher_id)
    _call(references.delete_teacher, session, actor, teacher)
