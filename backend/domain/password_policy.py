"""Règle de robustesse des mots de passe des comptes étudiants, enseignants et personnel."""

PASSWORD_MIN_LENGTH = 10
PASSWORD_MAX_LENGTH = 128


def password_problems(password: str, *, email: str | None = None) -> list[str]:
    """Retourne la liste des règles non respectées (vide si le mot de passe convient)."""
    problems: list[str] = []
    if len(password) < PASSWORD_MIN_LENGTH:
        problems.append(f"au moins {PASSWORD_MIN_LENGTH} caractères")
    if len(password) > PASSWORD_MAX_LENGTH:
        problems.append(f"au plus {PASSWORD_MAX_LENGTH} caractères")
    if not any(char.isalpha() for char in password):
        problems.append("au moins une lettre")
    if not any(char.isdigit() for char in password):
        problems.append("au moins un chiffre")
    if password.strip() != password:
        problems.append("aucune espace au début ni à la fin")
    if email:
        local_part = email.split("@", 1)[0].casefold()
        if password.casefold() in {email.casefold(), local_part}:
            problems.append("ne pas reprendre l’adresse électronique")
    return problems


def ensure_strong_password(password: str, *, email: str | None = None) -> str:
    problems = password_problems(password, email=email)
    if problems:
        raise ValueError("Le mot de passe doit contenir " + ", ".join(problems) + ".")
    return password
