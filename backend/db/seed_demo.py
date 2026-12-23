"""Explicitly seed clearly synthetic ENSPD demo accounts and reference lists."""

from __future__ import annotations

import argparse
import secrets
import string
import unicodedata
from datetime import UTC, datetime
from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.core.config import Settings, get_settings
from backend.core.security import hash_password
from backend.db.models.catalog import Person, Program
from backend.db.models.identity import Role, User, UserRole
from backend.db.models.reference import AcademicYear, Teacher
from backend.db.seed import ensure_roles
from backend.db.session import get_session_factory
from backend.domain.enums import AccountStatus




def generate_demo_password(length: int = 16) -> str:
    """Mot de passe aléatoire propre à chaque exécution (plus de secret partagé écrit dans le code)."""
    alphabet = string.ascii_letters + string.digits
    while True:
        candidate = "".join(secrets.choice(alphabet) for _ in range(length))
        if any(c.islower() for c in candidate) and any(c.isupper() for c in candidate) and any(c.isdigit() for c in candidate):
            return candidate


DEMO_DOMAIN = "demo.example.com"

# Specialities transcribed from the official ENSPD student handbook. These are
# reference rows only; the handbook notes that options can evolve.
PROGRAMS = (
    ("IPME", "Ingénierie de la production et de la maîtrise de l’énergie"),
    ("GFC", "Génie Frigorifique et Climatique"),
    ("ISM", "Ingénierie des Systèmes Mécatroniques"),
    ("IA", "Ingénierie Automobile"),
    ("IO-CP", "Ingénierie des Opérations – Capitaine de Pêche"),
    ("EN", "Électromécanique Navale"),
    ("IEE", "Ingénierie de l’Énergie Électrique"),
    ("ISA", "Ingénierie des Systèmes Automatisés"),
    ("QN", "Qualité et Normalisation"),
    ("HI", "Hygiène Industrielle"),
    ("SI", "Sécurité Industrielle"),
    ("EI", "Environnement Industriel"),
    ("CMP", "Construction Mécanique et Productique"),
    ("CMT", "Construction Métallique et Tuyauterie"),
    ("BCI", "Bâtiments et Constructions Industrielles"),
    ("TPO", "Travaux Publics et Ouvrages"),
    ("RT", "Réseaux et Télécommunications"),
    ("GL", "Génie Logiciel"),
    ("SSI", "Sécurité des Systèmes d’Information"),
    ("MSI", "Management des Systèmes d’Information"),
    ("CI", "Chimie Industrielle"),
    ("BI", "Bioprocédés Industriels"),
    ("GPH", "Génie Pharmaceutique"),
    ("CIM", "Capteurs, Instrumentation et Mesures"),
    ("TB", "Technologies Biomédicales"),
    ("MM", "Mécanique et Matériau"),
    ("GEE", "Géophysique, Eau et Environnement"),
    ("EEA", "Électronique, Électrotechnique et Automatique"),
    ("EG", "Énergie"),
)

ACADEMIC_YEARS = (2023, 2024, 2025, 2026)
TEACHER_GRADES = (
    "Professeur",
    "Maître de conférences",
    "Chargé de cours",
    "Assistant",
)


def _normalized_name(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value.casefold())
    return " ".join("".join(char for char in decomposed if not unicodedata.combining(char)).split())


def _upsert_user(
    session: Session,
    *,
    email: str,
    full_name: str,
    matricule: str | None,
    password_hash: str,
) -> User:
    user = session.scalar(select(User).where(User.email == email))
    if user is None:
        now = datetime.now(UTC)
        user = User(
            email=email,
            full_name=full_name,
            matricule=matricule,
            password_hash=password_hash,
            account_status=AccountStatus.ACTIVE,
            email_verified_at=now,
        )
        session.add(user)
        session.flush()
    # A repeat run must never reset a password or reactivate an account that an
    # administrator has since changed. Demo records are inserted once and then
    # treated like ordinary accounts.
    return user


def _assign_role(
    session: Session, user: User, role: Role, granted_by_id=None
) -> None:
    assignment = session.get(UserRole, (user.id, role.id))
    if assignment is None:
        session.add(
            UserRole(
                user_id=user.id,
                role_id=role.id,
                granted_by_id=granted_by_id,
                is_active=True,
            )
        )


def seed_demo_data(session: Session, password: str) -> dict[str, int]:
    roles, _ = ensure_roles(session)
    admin_id = session.scalar(select(User.id).where(User.email == "admin@mnemia.org"))
    password_hash = hash_password(password)

    for code, name in PROGRAMS:
        program = session.scalar(select(Program).where(Program.code == code))
        if program is None:
            session.add(Program(code=code, name=name, is_active=True))

    for year in ACADEMIC_YEARS:
        academic_year = session.scalar(select(AcademicYear).where(AcademicYear.year == year))
        label = f"{year}-{year + 1}"
        if academic_year is None:
            session.add(AcademicYear(year=year, label=label, is_active=True))
    session.flush()

    for index in range(1, 51):
        email = f"enseignant.demo{index:02d}@{DEMO_DOMAIN}"
        name = f"Enseignant démo {index:02d}"
        user = _upsert_user(
            session,
            email=email,
            full_name=name,
            matricule=f"DEMO-ENS-{index:04d}",
            password_hash=password_hash,
        )
        grade = TEACHER_GRADES[(index - 1) % len(TEACHER_GRADES)]
        if user.grade is None:
            user.grade = grade
        _assign_role(session, user, roles["teacher"], admin_id)
        person = session.scalar(select(Person).where(Person.email == email))
        if person is None:
            person = Person(
                full_name=name,
                normalized_name=_normalized_name(name),
                affiliation="ENSPD — profil fictif de démonstration",
                email=email,
            )
            session.add(person)
            session.flush()
        teacher = session.scalar(select(Teacher).where(Teacher.user_id == user.id))
        if teacher is None:
            teacher = Teacher(
                person_id=person.id,
                user_id=user.id,
                grade=grade,
                is_active=True,
            )
            session.add(teacher)

    for index in range(1, 51):
        email = f"etudiant.demo{index:02d}@{DEMO_DOMAIN}"
        user = _upsert_user(
            session,
            email=email,
            full_name=f"Étudiant démo {index:02d}",
            matricule=f"DEMO-ETU-{index:04d}",
            password_hash=password_hash,
        )
        _assign_role(session, user, roles["student"], admin_id)

    for index in range(1, 4):
        user = _upsert_user(
            session,
            email=f"personnel.demo{index:02d}@{DEMO_DOMAIN}",
            full_name=f"Personnel administratif démo {index:02d}",
            matricule=f"DEMO-ADM-{index:04d}",
            password_hash=password_hash,
        )
        _assign_role(session, user, roles["admin_staff"], admin_id)

    administrator = _upsert_user(
        session,
        email=f"administrateur.demo@{DEMO_DOMAIN}",
        full_name="Administrateur démo",
        matricule="DEMO-ADM-0004",
        password_hash=password_hash,
    )
    _assign_role(session, administrator, roles["administrator"], admin_id)
    session.flush()
    return {
        "teachers": 50,
        "students": 50,
        "admin_staff": 3,
        "administrators": 1,
        "programs": len(PROGRAMS),
        "academic_years": len(ACADEMIC_YEARS),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Ajoute des comptes et référentiels fictifs de démonstration."
    )
    parser.add_argument(
        "--confirm-demo-data",
        action="store_true",
        required=True,
        help="Confirme l’écriture de comptes de démonstration avec un mot de passe commun aléatoire (affiché une fois).",
    )
    parser.add_argument(
        "--target-neon-production",
        action="store_true",
        help="Autorise explicitement l’exécution ponctuelle contre une URL Neon (pas au démarrage de l’API).",
    )
    args = parser.parse_args()
    settings = get_settings()
    if settings.app_env == "production":
        raise SystemExit("Refusé : les comptes de démonstration ne doivent jamais être créés avec APP_ENV=production.")
    if args.target_neon_production:
        if not settings.database_url or not settings.migration_database_url:
            raise SystemExit(
                "Refusé : DATABASE_URL et MIGRATION_DATABASE_URL doivent cibler la branche Neon."
            )
        database_host = (urlsplit(settings.database_url).hostname or "").casefold()
        migration_host = (urlsplit(settings.migration_database_url).hostname or "").casefold()
        if not database_host.endswith("neon.tech") or not migration_host.endswith("neon.tech"):
            raise SystemExit(
                "Refusé : le mode Neon exige que DATABASE_URL et MIGRATION_DATABASE_URL soient des URL Neon."
            )
    else:
        database_host = (urlsplit(settings.database_url or "").hostname or "").casefold()
        if database_host.endswith("neon.tech"):
            raise SystemExit(
                "Refusé : la cible est Neon. Confirme explicitement avec --target-neon-production."
            )
        if settings.app_env != "development":
            raise SystemExit(
                "Refusé : sans --target-neon-production, ce seeder ne fonctionne qu’en développement local."
            )
    password = generate_demo_password()
    with get_session_factory().begin() as session:
        summary = seed_demo_data(session, password)
    target = "Neon" if args.target_neon_production else "PostgreSQL local"
    print(f"Données de démonstration ajoutées ou déjà présentes dans {target}.")
    print("Comptes créés au premier passage : 50 enseignants, 50 étudiants, 3 personnels, 1 administrateur.")
    print(f"Mot de passe initial commun (généré, affiché une seule fois) : {password}")
    print("Il ne s'applique qu'aux comptes créés par cette exécution ; change-le après les essais.")
    print("Adresses : *@demo.example.com (domaine réservé, aucun courriel ne part).")
    print(", ".join(f"{key}={value}" for key, value in summary.items()))


if __name__ == "__main__":
    main()
