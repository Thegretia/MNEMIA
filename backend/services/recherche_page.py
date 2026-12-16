import re               # pour découper le texte en mots
import unicodedata      # pour enlever les accents

# fausses données en attendant la base
MEMOIRES = [
    {"id": 1, "titre": "Archivage intelligent des mémoires", "annee": 2026, "statut": "publie", "confidentiel": False},
    {"id": 2, "titre": "Archivage numérique des documents", "annee": 2025, "statut": "publie", "confidentiel": False},
    {"id": 3, "titre": "Archivage intelligent des mémoires secrets", "annee": 2026, "statut": "publie", "confidentiel": True},
]

SEUIL = 0.5     # la moitié des mots du titre au minimum


def normaliser(texte: str) -> str:      # minuscules et sans accents
    decompose = unicodedata.normalize("NFKD", texte.lower())
    return "".join(c for c in decompose if not unicodedata.combining(c))


def mots(texte: str) -> set[str]:       # je découpe en mots, sans les petits
    return {m for m in re.findall(r"[a-z0-9]+", normaliser(texte)) if len(m) > 3}


def chercher(fiche: dict, role: str) -> list[dict]:     # je cherche les mémoires proches
    mots_page = mots(fiche.get("texte") or "")          # les mots de la page
    resultats = []
    for memoire in MEMOIRES:
        if memoire["statut"] != "publie":               # jamais les non publiés
            continue
        if memoire["confidentiel"] and role not in memoire.get("roles_autorises", []):  # droit explicite
            continue
        mots_titre = mots(memoire["titre"])             # les mots du titre
        score = len(mots_titre & mots_page) / len(mots_titre)   # part des mots retrouvés
        if score >= SEUIL:
            resultats.append({"id": memoire["id"], "titre": memoire["titre"],
                              "annee": memoire["annee"], "score": round(score, 2)})
    return sorted(resultats, key=lambda r: r["score"], reverse=True)[:5]    # les 5 meilleurs