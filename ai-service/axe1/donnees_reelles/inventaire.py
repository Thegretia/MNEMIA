"""Inventaire des vrais mémoires : empreintes, doublons, partage développement et lot scellé.

Usage : ``python -m donnees_reelles.inventaire --source <dossier des PDF> --prive <dossier privé>``.

Les doublons sont regroupés avant tout partage (copie exacte par SHA-256,
quasi-copie par le texte de couverture, signature retenue en D1). Les
parties d'un même mémoire déposées en fichiers distincts (couverture seule et
corps, natif et scan) sont reliées par le fichier privé ``liens_memoire.csv``
tenu par les annotateurs (décision D15). Chaque mémoire reste entier du même
côté. Le lot scellé reçoit sa propre empreinte, publiée avant toute évaluation.
"""

from __future__ import annotations

import argparse
import csv
import platform
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pdfplumber
from rapidfuzz.distance import Indel

from commun.config import RACINE_AXE1, Configuration, charger_configuration
from commun.corpus import RegistreIdentifiants
from commun.fichiers_json import ecrire_json
from commun.hachage import sha256_fichier, sha256_texte
from commun.journalisation import configurer_journal
from commun.pretraitement_image import normaliser_fond
from integration_recette.pipeline import detecter_type
from sous_axe_1_1_corpus.doublons import normaliser_signature_texte
from sous_axe_1_1_corpus.scan import compter_pages, rendre_pages

SORTIE_PUBLIQUE = RACINE_AXE1 / "resultats" / "donnees_reelles"
COLONNES_MANIFESTE = [
    "doc_id",
    "fichier",
    "sha256",
    "octets",
    "nb_pages",
    "type_pdf",
    "groupe",
    "memoire",
    "representant",
    "partie",
    "erreur",
]
journal = configurer_journal("inventaire_reel")


@dataclass
class Fiche:
    doc_id: str
    fichier: str
    sha256: str
    octets: int
    nb_pages: int = 0
    type_pdf: str = ""
    signature: str = ""
    erreur: str = ""


FICHIER_REGISTRE = "registre_identifiants.json"
FICHIER_LIENS = "liens_memoire.csv"


def identifiant(sha256: str, registre: RegistreIdentifiants) -> str:
    """Identifiant de la chaîne (MNM-4xxxxx), attribué par le registre privé d'après le contenu :
    il ne dépend jamais du nom du fichier, et deux copies exactes ont le même."""
    return registre.identifiant(sha256)


def texte_signature(chemin: Path, type_pdf: str, dpi: int, longueur_min: int = 0, pages_max: int = 1) -> str:
    """Signature de couverture : texte normalisé de la première page assez longue parmi les ``pages_max`` premières.

    Sur les vrais mémoires, la page 1 est parfois une dédicace de quelques mots
    (D14) : on passe alors à la page suivante. Sur le corpus synthétique, la
    page 1 dépasse toujours la longueur minimale, la signature est inchangée.
    """
    from sous_axe_1_4_extraction.ocr import MoteurTesseract

    signature = ""
    if type_pdf == "numerique":
        with pdfplumber.open(chemin) as pdf:
            for page in pdf.pages[:pages_max]:
                signature = normaliser_signature_texte(page.extract_text() or "")
                if len(signature) >= longueur_min:
                    return signature
        return signature
    for image in rendre_pages(chemin, dpi, pages_max):
        texte = MoteurTesseract("fra", psm=3).reconnaitre(normaliser_fond(np.asarray(image))).texte
        signature = normaliser_signature_texte(texte)
        if len(signature) >= longueur_min:
            return signature
    return signature


def decrire(chemin: Path, racine: Path, dpi: int, registre: RegistreIdentifiants, longueur_min: int = 0, pages_max: int = 1) -> Fiche:
    sha = sha256_fichier(chemin)
    fiche = Fiche(identifiant(sha, registre), chemin.relative_to(racine).as_posix(), sha, chemin.stat().st_size)
    try:
        fiche.nb_pages = compter_pages(chemin)
        fiche.type_pdf = detecter_type(chemin)
        fiche.signature = texte_signature(chemin, fiche.type_pdf, dpi, longueur_min, pages_max)
    except Exception as erreur:  # un PDF illisible est consigné, pas bloquant
        fiche.erreur = type(erreur).__name__
    return fiche


def grouper(fiches: list[Fiche], seuil: float, longueur_min: int = 0) -> dict[str, str]:
    """Renvoie {doc_id : groupe} ; deux fiches sont liées si même SHA-256 ou textes de couverture proches.

    Une signature de moins de ``longueur_min`` caractères (page de dédicace,
    page presque vide) ne départage pas deux documents : elle est exclue de la
    comparaison approchée (décision D14). Les copies exactes restent fusionnées
    par leur identifiant, qui dérive du SHA-256.
    """
    parent = {f.doc_id: f.doc_id for f in fiches}

    def racine(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def unir(a: str, b: str) -> None:
        ra, rb = racine(a), racine(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)

    # Même contenu, même identifiant : les copies exactes sont fusionnées d'office.
    exploitables = [f for f in fiches if f.signature and len(f.signature) >= longueur_min]
    for i, a in enumerate(exploitables):
        for b in exploitables[i + 1 :]:
            if Indel.normalized_distance(a.signature, b.signature) <= seuil:
                unir(a.doc_id, b.doc_id)
    return {f.doc_id: racine(f.doc_id) for f in fiches}


def charger_liens(chemin: Path) -> dict[str, list[str]]:
    """Lit ``memoire,doc_id`` (une ligne par document) ; renvoie {mémoire : [doc_id, ...]}.

    Le fichier reste dans le dossier privé : il ne contient que des
    identifiants MNM, mais il est établi en lisant les couvertures.
    """
    if not chemin.exists():
        return {}
    liens: dict[str, list[str]] = defaultdict(list)
    with chemin.open(newline="", encoding="utf-8") as flux:
        for ligne in csv.DictReader(flux):
            liens[ligne["memoire"].strip()].append(ligne["doc_id"].strip())
    return dict(liens)


def lier_memoires(groupes: dict[str, str], liens: dict[str, list[str]]) -> dict[str, str]:
    """Fusionne les groupes de copies qui appartiennent à un même mémoire (D15).

    Renvoie {doc_id : mémoire}, le mémoire étant le plus petit groupe fusionné.
    Un identifiant absent de l'inventaire est ignoré avec un avertissement.
    """
    parent = {groupe: groupe for groupe in set(groupes.values())}

    def racine(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for memoire, documents in sorted(liens.items()):
        connus = [groupes[d] for d in documents if d in groupes]
        if len(connus) < len(documents):
            journal.warning("lien %s : %d identifiant(s) absent(s) de l'inventaire", memoire, len(documents) - len(connus))
        for autre in connus[1:]:
            ra, rb = racine(connus[0]), racine(autre)
            if ra != rb:
                parent[max(ra, rb)] = min(ra, rb)
    return {doc_id: racine(groupe) for doc_id, groupe in groupes.items()}


def partager(groupes: dict[str, str], types: dict[str, str], proportion_scelle: float, graine: int) -> dict[str, str]:
    """Tire les groupes entiers, stratifiés par type de PDF, vers « developpement » ou « scelle ».

    ``groupes`` associe chaque document à son groupe ; depuis D15, on lui passe
    les mémoires reliés, de sorte que toutes les parties d'un mémoire tombent
    du même côté.
    """
    generateur = np.random.default_rng(graine)
    groupes_par_type: dict[str, list[str]] = defaultdict(list)
    for groupe in sorted(set(groupes.values())):
        groupes_par_type[types[groupe]].append(groupe)
    partie_groupe: dict[str, str] = {}
    for type_pdf in sorted(groupes_par_type):
        liste = groupes_par_type[type_pdf]
        ordre = generateur.permutation(len(liste))
        nombre_scelle = round(proportion_scelle * len(liste))
        for rang, indice in enumerate(ordre):
            partie_groupe[liste[indice]] = "scelle" if rang < nombre_scelle else "developpement"
    return {doc_id: partie_groupe[groupe] for doc_id, groupe in groupes.items()}


def empreinte_lot(sha_documents: list[str]) -> str:
    return sha256_texte("\n".join(sorted(sha_documents)) + "\n")


def inventorier(source: Path, prive: Path, config: Configuration) -> dict[str, Any]:
    parametres = config.section("donnees_reelles")
    chemins = sorted(p for p in source.rglob("*") if p.suffix.lower() == ".pdf")
    registre = RegistreIdentifiants(prive / FICHIER_REGISTRE)
    fiches_brutes = [
        decrire(c, source, parametres["dpi_signature"], registre, parametres["longueur_min_signature"], parametres["pages_max_signature"])
        for c in chemins
    ]
    registre.enregistrer()
    journal.info("%d fichiers PDF décrits", len(fiches_brutes))
    copies_par_id: dict[str, list[Fiche]] = defaultdict(list)
    for fiche in fiches_brutes:
        copies_par_id[fiche.doc_id].append(fiche)
    uniques = [copies[0] for copies in copies_par_id.values()]
    lisibles = [f for f in uniques if not f.erreur]
    groupes = grouper(lisibles, parametres["seuil_doublon_texte"], parametres["longueur_min_signature"])
    types = {f.doc_id: f.type_pdf for f in lisibles}
    liens = charger_liens(prive / FICHIER_LIENS)
    memoires = lier_memoires(groupes, liens)
    parties = partager(memoires, types, parametres["proportion_scelle"], parametres["graine_partage"])
    prive.mkdir(parents=True, exist_ok=True)
    with (prive / "manifeste_prive.csv").open("w", newline="", encoding="utf-8") as flux:
        ecrivain = csv.DictWriter(flux, fieldnames=COLONNES_MANIFESTE)
        ecrivain.writeheader()
        for fiche in fiches_brutes:
            groupe = groupes.get(fiche.doc_id, "")
            ecrivain.writerow(
                {
                    "doc_id": fiche.doc_id,
                    "fichier": fiche.fichier,
                    "sha256": fiche.sha256,
                    "octets": fiche.octets,
                    "nb_pages": fiche.nb_pages,
                    "type_pdf": fiche.type_pdf,
                    "groupe": groupe,
                    "memoire": memoires.get(fiche.doc_id, ""),
                    "representant": "oui" if groupe == fiche.doc_id and fiche is copies_par_id[fiche.doc_id][0] else "non",
                    "partie": parties.get(fiche.doc_id, ""),
                    "erreur": fiche.erreur,
                }
            )
    representants = [f for f in lisibles if groupes[f.doc_id] == f.doc_id]
    sha_par_partie: dict[str, list[str]] = defaultdict(list)
    for fiche in representants:
        sha_par_partie[parties[fiche.doc_id]].append(fiche.sha256)
    taille_groupes = Counter(groupes.values())
    taille_memoires = Counter(memoires[f.doc_id] for f in representants)
    pages = np.array([f.nb_pages for f in representants], dtype=float)
    resume: dict[str, Any] = {
        "fichiers_pdf": len(fiches_brutes),
        "copies_exactes_retirees": len(fiches_brutes) - len(uniques),
        "illisibles": len(uniques) - len(lisibles),
        "groupes_de_quasi_copies": sum(1 for n in taille_groupes.values() if n > 1),
        "documents_retires_comme_quasi_copies": len(lisibles) - len(representants),
        "documents_retenus": len(representants),
        "par_type": dict(Counter(f.type_pdf for f in representants)),
        "pages": {"mediane": float(np.median(pages)), "minimum": int(pages.min()), "maximum": int(pages.max())} if pages.size else {},
        "memoires_en_plusieurs_fichiers": sum(1 for n in taille_memoires.values() if n > 1),
        "documents_relies_a_un_autre": sum(n for n in taille_memoires.values() if n > 1),
        "memoires_distincts": len(taille_memoires),
        "parties": {partie: len(liste) for partie, liste in sorted(sha_par_partie.items())},
        "empreinte_lot_scelle_reel": empreinte_lot(sha_par_partie["scelle"]),
        "seuil_doublon_texte": parametres["seuil_doublon_texte"],
        "longueur_min_signature": parametres["longueur_min_signature"],
        "signatures_trop_courtes": sum(1 for f in lisibles if len(f.signature) < parametres["longueur_min_signature"]),
        "python": platform.python_version(),
    }
    ecrire_json(prive / "inventaire.json", resume)
    return resume


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("--source", type=Path, required=True)
    analyseur.add_argument("--prive", type=Path, required=True)
    analyseur.add_argument("--publier", action="store_true", help="copie l'inventaire anonyme dans resultats/donnees_reelles")
    arguments = analyseur.parse_args()
    resume = inventorier(arguments.source, arguments.prive, charger_configuration())
    if arguments.publier:
        ecrire_json(SORTIE_PUBLIQUE / "inventaire.json", resume)
    journal.info("%d documents retenus, lot scellé %s", resume["documents_retenus"], resume["empreinte_lot_scelle_reel"][:16])


if __name__ == "__main__":
    main()
