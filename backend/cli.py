"""Commande unique : un dossier de documents en entrée, catalogue.csv en sortie (EX01).

Exemple :
    python -m backend.cli --input mon_dossier --output catalogue.csv
"""
import argparse
import sys
from pathlib import Path

from sqlalchemy import select

from backend.core.config import get_settings
from backend.db.models.identity import User
from backend.db.models.ingestion import ProcessingJob
from backend.db.session import get_session_factory
from backend.domain.enums import JobStatus
from backend.schemas.imports import FileOutcome
from backend.services.catalogue_csv import write_catalogue
from backend.services.imports import (
    Processor,
    create_import,
    requeue_stale_jobs,
    run_job,
    stub_processor,
)

DEFAULT_USER_EMAIL = "admin@mnemia.org"


def run(
    input_dir: Path,
    output: Path,
    user_email: str = DEFAULT_USER_EMAIL,
    excel: bool = False,
    processor: Processor = stub_processor,
) -> int:
    """Traite le dossier et écrit le catalogue. Renvoie 0 si le fichier a été produit."""
    settings = get_settings()
    files = sorted(p for p in input_dir.iterdir() if p.is_file() and not p.name.startswith("."))
    if not files:
        print(f"Aucun fichier dans {input_dir}")
        return 1

    payload = []
    for path in files:
        with path.open("rb") as handle:
            payload.append((path.name, handle.read(settings.max_upload_bytes + 1)))

    with get_session_factory()() as session:
        user = session.scalar(select(User).where(User.email == user_email))
        if user is None:
            print(f"Utilisateur introuvable : {user_email} (lancer d'abord python -m backend.db.seed)")
            return 1

        _, results = create_import(session, settings, user, payload)
        session.commit()

        rejected = [r for r in results if r.outcome == FileOutcome.REJECTED]
        for result in rejected:
            print(f"  refusé : {result.filename} ({result.reason})")

        job_ids = [r.job_id for r in results if r.job_id is not None]
        # Reprise : traitements abandonnés d'un import précédent, remis en file.
        for batch_id in {session.get(ProcessingJob, job_id).batch_id for job_id in job_ids}:
            requeue_stale_jobs(session, batch_id)
        session.commit()

        # Un échec sur un fichier n'arrête jamais les autres (EX07).
        for job_id in job_ids:
            run_job(session, settings, job_id, processor)
            session.commit()

        failed = [
            job
            for job in (session.get(ProcessingJob, job_id) for job_id in job_ids)
            if job.status == JobStatus.FAILED
        ]
        for job in failed:
            print(f"  échec : {job.document.original_filename} ({job.error_code})")

        lines = write_catalogue(session, output, excel=excel, job_ids=job_ids)

    print(
        f"{len(files)} fichier(s) lu(s) : {lines} ligne(s) dans {output}, "
        f"{len(rejected)} refusé(s), {len(failed)} en échec."
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Traite un dossier de documents et produit catalogue.csv")
    parser.add_argument("--input", required=True, type=Path, help="Dossier contenant les documents")
    parser.add_argument("--output", default=Path("catalogue.csv"), type=Path)
    parser.add_argument("--excel", action="store_true", help="Ajoute un BOM pour l'ouverture dans Excel")
    parser.add_argument("--user-email", default=DEFAULT_USER_EMAIL)
    args = parser.parse_args(argv)
    if not args.input.is_dir():
        print(f"Dossier introuvable : {args.input}")
        return 1
    return run(args.input, args.output, args.user_email, args.excel)


if __name__ == "__main__":
    sys.exit(main())