"""Vocabulaire de la recherche : constantes versionnées, sans accès base ni réseau.

Toutes les valeurs sont écrites **sous forme normalisée** (voir ``normalize_text``).
Les poids et les listes sont des décisions provisoires, à valider et à calibrer sur
un jeu de test (voir ``docs/journal.md``).
"""

from __future__ import annotations

VOCABULARY_VERSION = "2026-12-16.1"

MAX_QUERY_CHARS = 200
MAX_KEYWORDS = 12
MIN_YEAR = 1990
NAME_MAX_WORDS = 3

DEFAULT_WEIGHT = 1.0
WEAK_WEIGHT = 0.25

STOP_WORDS: frozenset[str] = frozenset(
    ["a", "au", "aux", "avec", "ce", "ces", "cet", "cette", "ceci", "cela", "ca", "celle", "celles", "celui", "ceux", "chez", "comme", "contre", "dans", "de", "des", "du", "donc", "dont", "elle", "elles", "en", "entre", "es", "est", "et", "etais", "etait", "etant", "ete", "etre", "il", "ils", "je", "la", "le", "les", "leur", "leurs", "lui", "ma", "mais", "me", "mes", "moi", "mon", "ne", "ni", "nos", "notre", "nous", "on", "ou", "par", "pas", "pour", "qu", "que", "quel", "quelle", "quelles", "quels", "qui", "sa", "sans", "se", "ses", "si", "son", "sont", "sous", "sur", "ta", "te", "tes", "toi", "ton", "tu", "un", "une", "vers", "vos", "votre", "vous", "y"]
)

# Mots qui décrivent le type de document ou la façon de chercher, pas le sujet.
NOISE_WORDS: frozenset[str] = frozenset(
    ["memoire", "memoires", "these", "theses", "document", "documents", "pdf", "filiere", "annee", "sujet", "sujets", "travail", "travaux"]
)

# Mots banals : retenus comme mots-clés mais pesant peu dans le score.
WEAK_WORDS: frozenset[str] = frozenset(
    ["etude", "etudes", "rapport", "rapports", "analyse", "analyses", "systeme", "systemes", "monde", "conception", "mise", "place", "realisation"]
)

# Aucun jeu de test ne justifie encore de mot « fort » : la liste reste vide.
STRONG_WORDS: frozenset[str] = frozenset()

# Déclencheurs : suites de mots normalisés qui annoncent un nom de personne.
SUPERVISOR_TRIGGERS: tuple[tuple[str, ...], ...] = (
    ("encadre", "par"),
    ("encadree", "par"),
    ("encadres", "par"),
    ("encadrees", "par"),
    ("dirige", "par"),
    ("dirigee", "par"),
    ("diriges", "par"),
    ("dirigees", "par"),
    ("encadreur",),
    ("encadreurs",),
    ("encadrant",),
    ("encadrants",),
)
AUTHOR_TRIGGERS: tuple[tuple[str, ...], ...] = (
    ("ecrit", "par"),
    ("ecrite", "par"),
    ("ecrits", "par"),
    ("ecrites", "par"),
    ("auteur",),
    ("auteurs",),
)

# Titres ignorés à l'intérieur d'un nom capturé : « encadré par Dr Ngassa ».
TITLE_WORDS: frozenset[str] = frozenset(
    ["dr", "pr", "prof", "professeur", "docteur", "m", "mr", "mme", "mlle", "monsieur", "madame"]
)

# Mot qui introduit un code de filière très court (deux caractères ou moins).
PROGRAM_KEYWORD = "filiere"


def keyword_weight(word: str) -> float:
    """Weight of a normalized keyword."""
    if word in WEAK_WORDS:
        return WEAK_WEIGHT
    return DEFAULT_WEIGHT
