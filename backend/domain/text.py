"""Normalisation de texte partagée entre la recherche et l'import.

``normalize_text`` est un **contrat** : la valeur qu'elle produit pour un nom doit être
celle qui est écrite dans ``people.normalized_name``. Tant que le lot « import » ne
l'applique pas, les noms sont comparés à la requête telle que cette fonction la
normalise : toute donnée écrite autrement ne sera pas retrouvée.
"""

from __future__ import annotations

import re
import unicodedata

# Élisions françaises supprimées en début de mot : l'unesco -> unesco, qu'il -> il.
_ELISION = re.compile(r"(?<!\w)(?:qu|[ldjnsmct])'(?=\w)")
# Tout ce qui n'est ni lettre, ni chiffre, ni « + » ni « # » devient un espace
# (le tiret bas fait partie de \w et est traité comme de la ponctuation).
_SEPARATORS = re.compile(r"(?:[^\w+#]|_)+")


def normalize_text(value: str) -> str:
    """Return ``value`` lower-cased, without accents, élisions or punctuation."""
    text = unicodedata.normalize("NFKC", value).casefold()
    text = text.replace("\u2019", "'").replace("\u2018", "'").replace("\u02bc", "'")
    text = text.replace("\u0153", "oe")
    text = _ELISION.sub("", text)
    decomposed = unicodedata.normalize("NFD", text)
    text = "".join(char for char in decomposed if not unicodedata.combining(char))
    text = _SEPARATORS.sub(" ", text)
    return text.strip()
