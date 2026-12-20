"""Routes de lecture du catalogue : recherche et listes de référence.

Routeur court : les règles vivent dans ``services/search``. Erreurs au format
``{"detail": {"code", "message"}}`` attendu par le client.
"""

import csv
import re
from collections.abc import Iterator
from datetime import date
from tempfile import SpooledTemporaryFile
from typing import Annotated
from urllib.parse import quote
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.api.dependencies import CurrentUser, require_roles
from backend.core.config import Settings, get_settings
from backend.db.models.audit import AuditLog
from backend.db.models.identity import User
from backend.db.models.ingestion import DocumentSource
from backend.db.session import get_db
from backend.domain.enums import DocumentKind, DocumentStatus
from backend.schemas.memory_document import MemoryPdfRead
from backend.schemas.search import (
    MemoryItem,
    ReferencesResponse,
    SearchResponse,
    memory_item,
    references_response,
    search_response,
)
from backend.services import memory_documents as document_service
from backend.services.memory_access import ensure_access, get_memory
from backend.services.search.errors import ForbiddenFilter, SearchError
from backend.services.search.params import SearchRequest
from backend.services.search.service import (
    get_references,
    get_visible_memory,
    iter_search_hits,
    search_memories,
    supervised_memories,
)
from backend.services.search.visibility import local_today
from backend.storage.filesystem import private_file_path

router = APIRouter(tags=["Catalogue"])
StaffUser = Annotated[
    User, Depends(require_roles("admin_staff", "administrator", "super_admin"))
]
AppSettings = Annotated[Settings, Depends(get_settings)]
TeacherUser = Annotated[User, Depends(require_roles("teacher"))]

ERROR_RESPONSES = {
    401: {"description": "Authentification requise."},
    403: {"description": "`forbidden_filter` : filtre réservé au personnel administratif."},
    422: {"description": "`bad_filter` ou `bad_query` : paramètre invalide."},
}


def get_today() -> date:
    """Today in Cameroon; a dependency so tests can fix the date."""
    return local_today()


def _http_error(error: SearchError) -> HTTPException:
    return HTTPException(
        status_code=error.status_code,
        detail={"code": error.code, "message": error.message},
    )


def _audit_denied_filters(session: Session, user_id, error: ForbiddenFilter) -> None:
    # On ne journalise ni la phrase saisie ni les valeurs : seulement les noms de filtres refusés.
    session.add(
        AuditLog(
            actor_id=user_id,
            action="search.filter_denied",
            target_type="memories",
            outcome="denied",
            details={"filters": list(error.filters)},
        )
    )
    session.commit()


def _search_request(
    q: Annotated[str | None, Query(description="Phrase libre, 200 caractères au plus.")] = None,
    theme: Annotated[str | None, Query(description="Mots du thème.")] = None,
    auteur: Annotated[str | None, Query(description="Nom d'un auteur.")] = None,
    encadrant: Annotated[str | None, Query(description="Nom d'un encadrant.")] = None,
    annee: Annotated[str | None, Query(description="Année, 1990 à l'année suivante.")] = None,
    filiere: Annotated[
        str | None, Query(description="Code de filière (casse ignorée).")
    ] = None,
    statut: Annotated[
        str | None, Query(description="Personnel : a_verifier, publie, depublie, archive.")
    ] = None,
    acces: Annotated[
        str | None, Query(description="Personnel : normal, confidentiel, embargo.")
    ] = None,
    page: Annotated[str | None, Query(description="Page, à partir de 1.")] = None,
    page_size: Annotated[
        str | None, Query(description="Taille de page, 1 à 100 (20).")
    ] = None,
) -> SearchRequest:
    return SearchRequest(
        q=q,
        theme=theme,
        auteur=auteur,
        encadrant=encadrant,
        annee=annee,
        filiere=filiere,
        statut=statut,
        acces=acces,
        page=page,
        page_size=page_size,
    )


SearchQuery = Annotated[SearchRequest, Depends(_search_request)]


def _run_search(session: Session, user: User, request: SearchRequest, today: date):
    try:
        return search_memories(session, user, request, today)
    except ForbiddenFilter as error:
        _audit_denied_filters(session, user.id, error)
        raise _http_error(error) from error
    except SearchError as error:
        raise _http_error(error) from error


@router.get(
    "/memoires",
    response_model=SearchResponse,
    response_model_exclude_unset=True,
    responses=ERROR_RESPONSES,
    summary="Rechercher des mémoires",
    description=(
        "Phrase libre (`q`) et/ou filtres combinables. Seules les fiches que l'appelant est "
        "autorisé à consulter sont comptées et renvoyées. Un paramètre explicite remplace le "
        "critère de même famille détecté dans `q`. `statut` et `acces` sont réservés au personnel."
    ),
)
def list_memories(
    user: CurrentUser,
    session: Annotated[Session, Depends(get_db)],
    today: Annotated[date, Depends(get_today)],
    request: SearchQuery,
) -> SearchResponse:
    return search_response(_run_search(session, user, request, today))


def _csv_cell(value: object) -> str:
    """Keep spreadsheet applications from evaluating catalogue text as a formula."""
    if value is None:
        return ""
    text = str(value)
    first = text.lstrip(" \t\r\n")[:1]
    if first in {"=", "+", "-", "@"} or (first and ord(first) < 32):
        return "'" + text
    return text


@router.get(
    "/memoires/export.csv",
    response_class=StreamingResponse,
    responses={
        200: {"description": "Fichier CSV UTF-8 (BOM), séparateur point-virgule."},
        **ERROR_RESPONSES,
    },
    summary="Exporter les résultats de recherche en CSV",
    description=(
        "Reprend les mêmes filtres et les mêmes droits que GET /memoires. Exporte tous les "
        "résultats correspondants; page et page_size sont validés mais ignorés pour l’export. "
        "Les cellules dangereuses pour un tableur sont neutralisées."
    ),
)
def export_memories_csv(
    user: CurrentUser,
    session: Annotated[Session, Depends(get_db)],
    today: Annotated[date, Depends(get_today)],
    request: SearchQuery,
):
    spool = SpooledTemporaryFile(max_size=1024 * 1024, mode="w+", encoding="utf-8", newline="")
    spool.write("\ufeff")
    writer = csv.writer(spool, delimiter=";", lineterminator="\r\n")
    writer.writerow(
        [
            "id",
            "theme",
            "resume",
            "annee",
            "filiere",
            "auteurs",
            "encadrants",
            "statut",
            "acces",
            "embargo_jusquau",
            "cree_le",
            "pdf_url",
        ]
    )
    try:
        for hit in iter_search_hits(session, user, request, today):
            item = memory_item(hit)
            writer.writerow(
                [
                    str(item.id),
                    _csv_cell(item.theme),
                    _csv_cell(item.resume),
                    item.annee if item.annee is not None else "",
                    _csv_cell(item.filiere.code if item.filiere else None),
                    _csv_cell("; ".join(item.auteurs)),
                    _csv_cell("; ".join(item.encadrants)),
                    item.status,
                    item.acces,
                    item.embargo_until.isoformat() if item.embargo_until else "",
                    item.created_at.isoformat(),
                    item.pdf_url or "",
                ]
            )
    except ForbiddenFilter as error:
        spool.close()
        _audit_denied_filters(session, user.id, error)
        raise _http_error(error) from error
    except SearchError as error:
        spool.close()
        raise _http_error(error) from error
    except BaseException:
        spool.close()
        raise

    spool.seek(0)

    def stream_csv() -> Iterator[bytes]:
        try:
            while chunk := spool.read(64 * 1024):
                yield chunk.encode("utf-8")
        finally:
            spool.close()

    return StreamingResponse(
        stream_csv(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="mnemia-memoires.csv"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get(
    "/references",
    response_model=ReferencesResponse,
    responses={401: ERROR_RESPONSES[401]},
    summary="Filières actives et années disponibles",
    description="Les années proviennent uniquement des fiches visibles par l'appelant.",
)
def list_references(
    user: CurrentUser,
    session: Annotated[Session, Depends(get_db)],
    today: Annotated[date, Depends(get_today)],
) -> ReferencesResponse:
    return references_response(get_references(session, user, today))


@router.get(
    "/memoires/{memory_id}",
    response_model=MemoryItem,
    responses={404: {"description": "Mémoire introuvable ou non accessible."}},
    summary="Consulter une fiche mémoire",
    description=(
        "Retourne une fiche uniquement si elle satisfait les mêmes règles de visibilité que "
        "la recherche du catalogue. Une fiche absente et une fiche interdite renvoient toutes "
        "deux 404."
    ),
)
def read_memory(
    memory_id: UUID,
    user: CurrentUser,
    session: Annotated[Session, Depends(get_db)],
    today: Annotated[date, Depends(get_today)],
) -> MemoryItem:
    hit = get_visible_memory(session, user, memory_id, today)
    if hit is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Mémoire introuvable.")
    return memory_item(hit)


@router.get(
    "/enseignants/me/memoires-encadres",
    response_model=list[MemoryItem],
    summary="Lister les mémoires encadrés par l’enseignant connecté",
    description=(
        "La relation est établie avec le profil enseignant actif lié au compte connecté. "
        "Les mémoires sont ensuite filtrés avec les mêmes règles de visibilité que le catalogue."
    ),
)
def list_my_supervised_memories(
    user: TeacherUser,
    session: Annotated[Session, Depends(get_db)],
    today: Annotated[date, Depends(get_today)],
    limit: Annotated[
        int, Query(ge=1, le=100, description="Nombre de résultats (50 par défaut).")
    ] = 50,
    offset: Annotated[int, Query(ge=0, description="Décalage de pagination.")] = 0,
) -> list[MemoryItem]:
    hits = supervised_memories(session, user, today, limit=limit, offset=offset)
    return [memory_item(hit) for hit in hits]


def _parse_byte_range(value: str | None, total: int) -> tuple[int, int] | None:
    if not value:
        return None
    unit, separator, specification = value.partition("=")
    if not separator or unit.strip().casefold() != "bytes" or "," in specification:
        return None
    match = re.fullmatch(r"\s*(\d*)-(\d*)\s*", specification)
    if match is None or not any(match.groups()) or total <= 0:
        raise ValueError("Plage d’octets non satisfaisable.")

    first, last = match.groups()
    if not first:
        suffix_length = int(last)
        if suffix_length <= 0:
            raise ValueError("Plage d’octets non satisfaisable.")
        return max(0, total - suffix_length), total - 1

    start = int(first)
    if start >= total:
        raise ValueError("Plage d’octets non satisfaisable.")
    end = min(int(last), total - 1) if last else total - 1
    if end < start:
        raise ValueError("Plage d’octets non satisfaisable.")
    return start, end


def _inline_disposition(filename: str) -> str:
    clean = "".join(char for char in filename if char.isprintable()).replace("\\", "_")
    clean = clean.replace('"', "'").strip() or "memoire.pdf"
    ascii_name = clean.encode("ascii", "ignore").decode("ascii") or "memoire.pdf"
    return f"inline; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(clean, safe='')}"


@router.get(
    "/memoires/{memory_id}/pdf",
    summary="Lire le PDF privé d’un mémoire",
    description=(
        "Vérifie les droits au moment de chaque requête. Prend en charge une plage d’octets "
        "simple (`Range: bytes=...`) pour la navigation du lecteur PDF."
    ),
    responses={
        206: {"description": "Contenu partiel demandé avec Range."},
        403: {"description": "Le mémoire est confidentiel ou sous embargo."},
        404: {"description": "Mémoire ou PDF introuvable."},
        416: {"description": "Plage d’octets invalide ou hors du fichier."},
    },
)
def read_memory_pdf(
    memory_id: UUID,
    request: Request,
    user: CurrentUser,
    session: Annotated[Session, Depends(get_db)],
    settings: AppSettings,
):
    memory = get_memory(session, memory_id)
    ensure_access(user, memory)
    document = session.scalar(
        select(DocumentSource)
        .where(
            DocumentSource.memory_id == memory.id,
            DocumentSource.kind == DocumentKind.MEMORY_PDF,
            DocumentSource.status.in_([DocumentStatus.RECEIVED, DocumentStatus.READY]),
        )
        .order_by(DocumentSource.created_at.desc(), DocumentSource.id.desc())
    )
    if document is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="PDF introuvable.")

    path = private_file_path(settings.storage_root, document.storage_key)
    try:
        total = path.stat().st_size
        if not path.is_file():
            raise FileNotFoundError(path)
    except OSError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="PDF introuvable.") from error

    etag = f'"{document.sha256}"'
    range_header = request.headers.get("range")
    if_range = request.headers.get("if-range")
    if range_header and if_range and if_range != etag:
        range_header = None
    try:
        selected_range = _parse_byte_range(range_header, total)
    except ValueError:
        return Response(
            status_code=status.HTTP_416_RANGE_NOT_SATISFIABLE,
            headers={"Accept-Ranges": "bytes", "Content-Range": f"bytes */{total}"},
        )

    start, end = selected_range if selected_range else (0, total - 1)
    content_length = end - start + 1 if total else 0
    try:
        source = path.open("rb")
        source.seek(start)
    except OSError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="PDF introuvable.") from error

    def stream_file():
        remaining = content_length
        try:
            while remaining > 0:
                chunk = source.read(min(1024 * 1024, remaining))
                if not chunk:
                    break
                remaining -= len(chunk)
                yield chunk
        finally:
            source.close()

    headers = {
        "Accept-Ranges": "bytes",
        "Cache-Control": "private, no-store",
        "Content-Disposition": _inline_disposition(document.original_filename),
        "Content-Length": str(content_length),
        "ETag": etag,
        "X-Content-Type-Options": "nosniff",
    }
    if selected_range:
        headers["Content-Range"] = f"bytes {start}-{end}/{total}"
    return StreamingResponse(
        stream_file(),
        media_type="application/pdf",
        status_code=status.HTTP_206_PARTIAL_CONTENT if selected_range else status.HTTP_200_OK,
        headers=headers,
    )


@router.put(
    "/staff/memories/{memory_id}/pdf",
    response_model=MemoryPdfRead,
    summary="Remplacer le PDF privé d’un mémoire",
    description=(
        "Réservé au personnel. Vérifie le PDF, le stocke en privé, supprime l’ancienne version "
        "et ses passages/index associés. Le document reste disponible au lecteur et peut être "
        "réindexé avec `POST /staff/memories/{memory_id}/chat/index-pdf`. Limite : 50 Mio."
    ),
    responses={
        401: {"description": "Authentification requise."},
        403: {"description": "Rôle personnel requis."},
        404: {"description": "Mémoire introuvable."},
        413: {"description": "Le PDF dépasse 50 Mio."},
        415: {"description": "Signature PDF invalide."},
        422: {"description": "PDF vide, chiffré ou illisible."},
    },
)
def replace_memory_pdf(
    memory_id: UUID,
    user: StaffUser,
    session: Annotated[Session, Depends(get_db)],
    settings: AppSettings,
    file: Annotated[UploadFile, File(description="Nouveau PDF du mémoire, 50 Mio maximum.")],
) -> MemoryPdfRead:
    content = file.file.read(document_service.MAX_MEMORY_PDF_BYTES + 1)
    try:
        return document_service.replace_memory_pdf(
            session, user, memory_id, file.filename, content, settings
        )
    except document_service.MemoryPdfError as error:
        raise HTTPException(error.status_code, detail=error.detail) from error


@router.delete(
    "/staff/memories/{memory_id}/pdf",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Supprimer le PDF privé d’un mémoire",
    description=(
        "Réservé au personnel. Supprime le fichier privé, les passages indexés, leurs embeddings "
        "et les résultats/jobs liés au document."
    ),
    responses={
        401: {"description": "Authentification requise."},
        403: {"description": "Rôle personnel requis."},
        404: {"description": "Mémoire ou PDF introuvable."},
    },
)
def delete_memory_pdf(
    memory_id: UUID,
    user: StaffUser,
    session: Annotated[Session, Depends(get_db)],
    settings: AppSettings,
) -> None:
    try:
        document_service.delete_memory_pdfs(session, user, memory_id, settings)
    except document_service.MemoryPdfNotFound as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="PDF introuvable.") from error
