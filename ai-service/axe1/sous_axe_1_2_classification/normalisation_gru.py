"""Normalisation conservatrice du texte pour la branche GRU (Axe 1, sous-axe 1.2).

Principe : on uniformise la forme des caractères, sans jamais supprimer
ni corriger de mots. La même fonction doit servir à l'entraînement,
à la validation et à l'inférence.

DÉPENDANCES (voir README_normalisation_gru.md) :
  - Transcriptions du train (doc_id, texte, label) : à fournir par
    KPOUMIE / KONO (J1), FOUODJI (textes natifs), LINAMOU (scans),
    TSAGUE (labels). Nécessaires uniquement pour VALIDER les règles.
  - Le test scellé n'est JAMAIS utilisé ici.
"""

import json
import re
import sys
import unicodedata
from collections import Counter

# Ligatures typographiques fréquentes dans les PDF (œ/æ sont conservés :
# ce sont de vraies lettres du français).
_SUBSTITUTIONS = {
    "\ufb00": "ff",
    "\ufb01": "fi",
    "\ufb02": "fl",
    "\ufb03": "ffi",
    "\ufb04": "ffl",
    "\u2019": "'",  # apostrophe typographique
    "\u2018": "'",
    "\u02bc": "'",
    "\u201c": '"',  # guillemets anglais
    "\u201d": '"',
}
_TABLE = str.maketrans(_SUBSTITUTIONS)

# Mots discriminants à ne jamais effacer (contrôle dans les tests).
MOTS_PROTEGES = [
    "mémoire", "thèse", "encadreur", "encadrant", "présenté", "par",
    "soutenu", "résumé", "université", "master", "licence", "année",
]


def nettoyer_texte_gru(texte):
    """Retourne le texte nettoyé. None ou texte vide -> chaîne vide.

    Règles (dans l'ordre) :
      1. Unicode NFC (accents composés).
      2. Ligatures et apostrophes/guillemets typographiques uniformisés.
      3. Caractères invisibles (soft hyphen, zero-width) supprimés ;
         caractères de contrôle remplacés par une espace.
      4. Espaces et sauts de ligne multiples réduits à une seule espace.
      5. Minuscules. Accents, ponctuation et chiffres conservés.
    Aucune correction de mot, aucun mot vide supprimé, pas de lemmatisation.
    """
    if texte is None:
        return ""
    t = unicodedata.normalize("NFC", str(texte)).translate(_TABLE)
    sortie = []
    for car in t:
        categorie = unicodedata.category(car)
        if categorie == "Cf":
            continue
        if categorie == "Cc":
            sortie.append(" ")
        else:
            sortie.append(car)
    t = " ".join("".join(sortie).split())
    return unicodedata.normalize("NFC", t.lower())


def _mots(texte):
    return re.findall(r"\w+", texte.lower())


def rapport_mots_frequents(corpus, top=30):
    """Contrôle anti-perte : pour chaque classe, liste les mots les plus
    fréquents du texte brut qui n'existent plus après nettoyage.

    corpus : liste de dicts {"doc_id": ..., "texte": ..., "label": ...}
    Une liste "mots_perdus" non vide n'est pas forcément une erreur
    (ex. ligature « ﬁnal » devenue « final ») : elle sert à relire.
    """
    rapport = {}
    for label in sorted({d["label"] for d in corpus}):
        avant, apres = Counter(), Counter()
        for d in corpus:
            if d["label"] != label:
                continue
            brut = d.get("texte") or ""
            avant.update(_mots(brut))
            apres.update(_mots(nettoyer_texte_gru(brut)))
        frequents = [m for m, _ in avant.most_common(top)]
        rapport[label] = {
            "mots_frequents": frequents,
            "mots_perdus": [m for m in frequents if apres[m] == 0],
        }
    return rapport


if __name__ == "__main__":
    # Usage : python normalisation_gru.py transcriptions_train.json
    # Format attendu (À CONFIRMER avec KPOUMIE) :
    #   [{"doc_id": "...", "texte": "...", "label": "memoire|autre"}, ...]
    if len(sys.argv) != 2:
        sys.exit("Usage : python normalisation_gru.py transcriptions_train.json")
    with open(sys.argv[1], encoding="utf-8") as f:
        donnees = json.load(f)
    print(json.dumps(rapport_mots_frequents(donnees), ensure_ascii=False, indent=2))
