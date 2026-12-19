"""Index d'entrée du classifieur, construit depuis le corpus de la chaîne (identifiants MNM-XXXXXX).

Une ligne par document du développement (jamais le test scellé) :
doc_id, label, type_pdf, pli, split, image (page 1), texte, texte_source, sha256_image.

* ``pli`` et ``split`` viennent de ``decoupage.json`` (pli 0 = validation, plis 1 à 4 = entraînement) ;
* ``texte`` est celui que lit la branche texte de la chaîne (cache ``textes_classification.json``,
  texte natif ou OCR des deux premières pages). Si le cache n'existe pas encore, l'index prend le
  texte de vérité des quatre champs et l'indique dans ``texte_source`` (``verite``) ;
* ``sha256_image`` est recalculé et comparé à l'empreinte du manifeste.

Usage (depuis ai-service/axe1, MNEMIA_AXE1_DONNEES défini) :
    python -m sous_axe_1_2_classification.construire_index
"""

from __future__ import annotations

import argparse
import csv
import hashlib
from pathlib import Path
from typing import Any

from commun.config import RACINE_AXE1, Configuration, charger_configuration
from commun.corpus import DocumentCorpus, charger_corpus
from commun.fichiers_json import lire_json

COLONNES = ["doc_id", "label", "type_pdf", "pli", "split", "image", "texte", "texte_source", "sha256_image"]
SORTIE_DEFAUT = RACINE_AXE1 / "resultats" / "1_2_classification" / "index_classifieur.csv"


def texte_de_verite(champs: dict[str, Any]) -> str:
    morceaux: list[str] = []
    for nom in ("theme", "auteurs", "encadrants", "annee"):
        valeur = champs.get(nom, "")
        morceaux += valeur if isinstance(valeur, list) else [str(valeur)]
    return " ".join(m.strip() for m in morceaux if m and m.strip())


def lire_textes_chaine(config: Configuration) -> dict[str, str]:
    cache = config.chemin("caches") / "textes_classification.json"
    return dict(lire_json(cache)["textes"]) if cache.exists() else {}


def ligne_index(document: DocumentCorpus, textes: dict[str, str], racine: Path) -> dict[str, Any]:
    if not document.page1.is_file():
        raise FileNotFoundError(f"{document.doc_id} : page 1 absente ({document.page1})")
    empreinte = hashlib.sha256(document.page1.read_bytes()).hexdigest()
    if empreinte != document.sha256_page1:
        raise ValueError(f"{document.doc_id} : empreinte de la page 1 différente du manifeste")
    if document.doc_id in textes:
        texte, source = textes[document.doc_id], "chaine"
    else:
        texte, source = texte_de_verite(document.champs), "verite"
    return {
        "doc_id": document.doc_id,
        "label": document.label,
        "type_pdf": document.type_pdf,
        "pli": document.pli,
        "split": document.split,
        "image": document.page1.relative_to(racine).as_posix(),
        "texte": " ".join(texte.split()),
        "texte_source": source,
        "sha256_image": empreinte,
    }


def construire(config: Configuration | None = None) -> list[dict[str, Any]]:
    config = config or charger_configuration()
    textes = lire_textes_chaine(config)
    return [ligne_index(d, textes, config.racine_donnees) for d in charger_corpus(config)]


def ecrire(lignes: list[dict[str, Any]], sortie: Path) -> None:
    sortie.parent.mkdir(parents=True, exist_ok=True)
    with sortie.open("w", encoding="utf-8", newline="") as flux:
        ecrivain = csv.DictWriter(flux, fieldnames=COLONNES, lineterminator="\n")
        ecrivain.writeheader()
        ecrivain.writerows(lignes)


def main(argv: list[str] | None = None) -> None:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("--sortie", type=Path, default=SORTIE_DEFAUT)
    arguments = analyseur.parse_args(argv)
    lignes = construire()
    ecrire(lignes, arguments.sortie)
    sources = {s: sum(1 for ligne in lignes if ligne["texte_source"] == s) for s in ("chaine", "verite")}
    print(f"{len(lignes)} documents -> {arguments.sortie} (texte : {sources})")


if __name__ == "__main__":
    main()
