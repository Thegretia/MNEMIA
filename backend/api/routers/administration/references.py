"""Listes de référence : lecture pour tout utilisateur connecté, écriture pour l’administrateur."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, status

from backend.api.dependencies import CurrentUser
from backend.api.routers.administration.common import (
    AUTH_ERRORS,
    AdminUser,
    DbSession,
    call_service,
)
from backend.db.models.catalog import Program
from backend.db.models.reference import AcademicYear
from backend.schemas.admin.references import (
    AcademicYearCreate,
    AcademicYearRead,
    AcademicYearUpdate,
    ProgramCreate,
    ProgramRead,
    ProgramUpdate,
    TeacherCreate,
    TeacherPublicRead,
    TeacherRead,
    TeacherUpdate,
)
from backend.services.admin import references
from backend.services.roles import effective_role_codes

router = APIRouter(prefix="/references", tags=["Listes de référence"])
IncludeInactive = Annotated[
    bool, Query(description="Inclure les entrées désactivées (gestion de la liste).")
]

WRITE_ERRORS = {
    **AUTH_ERRORS,
    404: {"description": "Entrée introuvable."},
    409: {"description": "Doublon, ou entrée encore utilisée par des mémoires."},
}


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
    return call_service(references.create_program, session, actor, payload)


@router.patch(
    "/programs/{program_id}",
    response_model=ProgramRead,
    summary="Modifier, désactiver ou réactiver une filière",
    responses=WRITE_ERRORS,
)
def update_program(
    program_id: UUID, payload: ProgramUpdate, actor: AdminUser, session: DbSession
) -> Program:
    program = call_service(references.get_program, session, program_id)
    return call_service(references.update_program, session, actor, program, payload)


@router.delete(
    "/programs/{program_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Supprimer une filière inutilisée",
    responses=WRITE_ERRORS,
)
def delete_program(program_id: UUID, actor: AdminUser, session: DbSession) -> None:
    program = call_service(references.get_program, session, program_id)
    call_service(references.delete_program, session, actor, program)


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
    return call_service(references.create_year, session, actor, payload)


@router.patch(
    "/years/{year_id}",
    response_model=AcademicYearRead,
    summary="Modifier, désactiver ou réactiver une année",
    responses=WRITE_ERRORS,
)
def update_year(
    year_id: UUID, payload: AcademicYearUpdate, actor: AdminUser, session: DbSession
) -> AcademicYear:
    year = call_service(references.get_year, session, year_id)
    return call_service(references.update_year, session, actor, year, payload)


@router.delete(
    "/years/{year_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Supprimer une année inutilisée",
    responses=WRITE_ERRORS,
)
def delete_year(year_id: UUID, actor: AdminUser, session: DbSession) -> None:
    year = call_service(references.get_year, session, year_id)
    call_service(references.delete_year, session, actor, year)


# --- Enseignants --------------------------------------------------------------------------------


MANAGEMENT_ROLES = {"admin_staff", "administrator", "super_admin"}


@router.get(
    "/teachers",
    response_model=list[TeacherRead | TeacherPublicRead],
    summary="Lister les enseignants",
    description=(
        "Le personnel et les administrateurs reçoivent la fiche complète (e-mail, compte lié, "
        "entrées désactivées, nombre de mémoires). Les autres comptes ne voient que les enseignants "
        "actifs, avec nom et grade."
    ),
)
def list_teachers(
    user: CurrentUser,
    session: DbSession,
    include_inactive: IncludeInactive = False,
    q: Annotated[str | None, Query(max_length=120, description="Recherche sur le nom.")] = None,
) -> list[TeacherRead] | list[TeacherPublicRead]:
    if not effective_role_codes(user) & MANAGEMENT_ROLES:
        teachers = references.list_teachers(session, include_inactive=False, query=q)
        return references.serialize_public_teachers(teachers)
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
    teacher = call_service(references.create_teacher, session, actor, payload)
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
    teacher = call_service(references.get_teacher, session, teacher_id)
    teacher = call_service(references.update_teacher, session, actor, teacher, payload)
    return references.serialize_teachers(session, [teacher])[0]


@router.delete(
    "/teachers/{teacher_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Supprimer un enseignant jamais cité",
    responses=WRITE_ERRORS,
)
def delete_teacher(teacher_id: UUID, actor: AdminUser, session: DbSession) -> None:
    teacher = call_service(references.get_teacher, session, teacher_id)
    call_service(references.delete_teacher, session, actor, teacher)
