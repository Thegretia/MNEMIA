"""Données de démonstration du stockage privé (développement uniquement).

Crée un compte étudiant, un compte personnel administratif et trois mémoires publiés
(accès normal, confidentiel, sous embargo), puis affiche leurs identifiants pour
les essais dans Swagger. Refuse de s'exécuter en production.

    python -m backend.db.demo_storage
"""

from __future__ import annotations

import argparse
import secrets
from datetime import date, timedelta
from pathlib import Path

from sqlalchemy import select

from backend.core.config import get_settings
from backend.core.security import hash_password
from backend.db.models.catalog import Memory
from backend.db.models.identity import Role, User, UserRole
from backend.db.session import get_session_factory
from backend.domain.enums import AccessLevel, AccountStatus, PublicationStatus, ReviewStatus


DEMO_USERS = (
    ("demo.etudiant@mnemia.org", "Étudiant de démonstration", "student"),
    ("demo.agent@mnemia.org", "Agent administratif de démonstration", "admin_staff"),
)


def build_pdf(lines: list[str]) -> bytes:
    """Petit PDF valide d'une page (police Helvetica), affichable par tout navigateur."""
    def escape(text: str) -> str:
        return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    stream_lines = ["BT", "/F1 22 Tf", "72 720 Td", "28 TL"]
    for index, line in enumerate(lines):
        stream_lines.append(f"({escape(line)}) Tj" if index == 0 else f"T* ({escape(line)}) Tj")
    stream_lines.append("ET")
    content = "\n".join(stream_lines).encode("cp1252")

    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
        b"/Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    ]
    output = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(output))
        output += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(output)
    output += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    for offset in offsets:
        output += f"{offset:010d} 00000 n \n".encode()
    output += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(output)


def write_demo_files(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "memoire-v1.pdf").write_bytes(build_pdf([
        "MNEMIA - Memoire de demonstration", "VERSION 1 (originale)", "",
        "Theme : Classification de pages de garde", "Auteur : Etudiant Demo", "Annee : 2026",
    ]))
    (directory / "memoire-v2.pdf").write_bytes(build_pdf([
        "MNEMIA - Memoire de demonstration", "VERSION 2 (corrigee apres soutenance)", "",
        "Theme : Classification de pages de garde", "Auteur : Etudiant Demo", "Annee : 2026",
    ]))
    (directory / "faux.pdf").write_bytes(b"Ceci est un simple fichier texte renomme en .pdf\n")
    print(f"Fichiers de démonstration écrits dans : {directory}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Données de démonstration du stockage privé.")
    parser.add_argument("--fichiers", type=Path, help="Écrire aussi les PDF de démonstration dans ce dossier.")
    args = parser.parse_args()

    # Refus avant toute écriture, sur le disque comme en base.
    settings = get_settings()
    if settings.app_env == "production":
        raise SystemExit("Refusé : ce script de démonstration ne s’exécute pas en production.")

    if args.fichiers:
        write_demo_files(args.fichiers)

    with get_session_factory().begin() as session:
        roles = {role.code: role for role in session.scalars(select(Role)).all()}
        if not roles:
            raise SystemExit("Aucun rôle en base : lance d’abord `python -m backend.db.seed`.")

        print("Comptes de démonstration :")
        for email, name, role_code in DEMO_USERS:
            user = session.scalar(select(User).where(User.email == email))
            password = secrets.token_urlsafe(12)
            if user is None:
                user = User(full_name=name, email=email, account_status=AccountStatus.ACTIVE,
                            password_hash=hash_password(password))
                session.add(user)
                session.flush()
                session.add(UserRole(user_id=user.id, role_id=roles[role_code].id, is_active=True))
            else:
                user.password_hash = hash_password(password)
                user.failed_login_attempts = 0
                user.locked_until = None
            print(f"  {role_code:<12} {email}  mot de passe : {password}")

        memories = {
            "normal": Memory(theme="Démo — mémoire en accès normal", year=2026),
            "confidentiel": Memory(theme="Démo — mémoire confidentiel", year=2026,
                                   access_level=AccessLevel.CONFIDENTIAL),
            "embargo": Memory(theme="Démo — mémoire sous embargo", year=2026,
                              access_level=AccessLevel.EMBARGOED,
                              embargo_until=date.today() + timedelta(days=90)),
        }
        for memory in memories.values():
            memory.publication_status = PublicationStatus.PUBLISHED
            memory.review_status = ReviewStatus.APPROVED
            session.add(memory)
        session.flush()
        print("\nMémoires publiés créés :")
        for label, memory in memories.items():
            print(f"  {label:<13} {memory.id}")


if __name__ == "__main__":
    main()
