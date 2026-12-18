"""Lecture unique du corpus de développement pour les travaux de l'axe 1.

Tous les modules qui consomment le corpus synthétique (index, pipeline image, branche
MobileNetV3, scans simulés, jeu YOLO) passent par ce module. Il garantit trois choses :

1. un seul format d'identifiant, ``MNM-XXXXXX`` (six chiffres), celui du contrat ;
2. le découpage de l'équipe (``decoupage.json``) : pli 0 = validation, plis 1 à 4 =
   entraînement ; le test scellé n'est jamais lu ;
3. un seul repère pour les boîtes : pixels de la page 1 rendue au ``dpi_rendu``,
   coins ``x0, y0, x1, y1`` et classes ``THEME``, ``AUTEURS``, ``ENCADRANTS``, ``ANNEE``.

Plages d'identifiants réservées (toutes au format du contrat) :

* ``MNM-000001`` à ``MNM-399999`` : corpus principal (``construire_corpus``) ;
* ``MNM-400001`` à ``MNM-449999`` : PDF de démonstration (``generer_pdf_demo``) ;
* ``MNM-450001`` à ``MNM-499999`` : pages jouets du sous-axe 1.3 (``yolo/make_toy_dataset``) ;
* ``MNM-500001`` à ``MNM-999999`` : scans simulés dérivés d'un document des deux
  plages précédentes, identifiant source + 500000 (``simuler_scans``).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from commun.config import Configuration, charger_configuration
from commun.contrats import CLASSES_ZONES
from commun.fichiers_json import lire_json

MOTIF_DOC_ID = re.compile(r"^MNM-[0-9]{6}$")
_MOTIF_DANS_NOM = re.compile(r"(MNM-[0-9]{6})")
PLAGE_CORPUS = (1, 399_999)
PLAGE_DEMO = (400_001, 449_999)
PLAGE_JOUET = (450_001, 499_999)
DECALAGE_SCAN = 500_000

# Noms des classes en minuscules (cahier des charges, jeu YOLO) <-> classes du contrat.
CLASSES_MINUSCULES = ["titre", "auteurs", "encadrants", "annee"]
VERS_CONTRAT = dict(zip(CLASSES_MINUSCULES, CLASSES_ZONES, strict=True)) | {"theme": "THEME"}
VERS_MINUSCULES = dict(zip(CLASSES_ZONES, CLASSES_MINUSCULES, strict=True))

SPLITS = ("entrainement", "validation")


def verifier_doc_id(doc_id: str) -> str:
    """Renvoie ``doc_id`` s'il suit le contrat, sinon lève ``ValueError``."""
    if not isinstance(doc_id, str) or not MOTIF_DOC_ID.match(doc_id):
        raise ValueError(f"identifiant hors contrat : {doc_id!r} (attendu MNM- suivi de 6 chiffres)")
    return doc_id


def numero(doc_id: str) -> int:
    return int(verifier_doc_id(doc_id)[4:])


def doc_id_de_numero(n: int) -> str:
    if not 1 <= n <= 999_999:
        raise ValueError(f"numéro hors plage : {n}")
    return f"MNM-{n:06d}"


def doc_id_depuis_nom(nom: str) -> str | None:
    """Extrait l'identifiant d'un nom de fichier (``MNM-000012_p1.png`` -> ``MNM-000012``)."""
    trouve = _MOTIF_DANS_NOM.search(Path(nom).name)
    return trouve.group(1) if trouve else None


def id_scan_simule(doc_id_source: str) -> str:
    """Identifiant du scan simulé d'un document : numéro source + 500000."""
    n = numero(doc_id_source)
    if not PLAGE_CORPUS[0] <= n <= PLAGE_JOUET[1]:
        raise ValueError(f"{doc_id_source} est déjà dans la plage des scans simulés")
    return doc_id_de_numero(n + DECALAGE_SCAN)


def id_source_du_scan(scan_id: str) -> str:
    n = numero(scan_id)
    if n <= DECALAGE_SCAN:
        raise ValueError(f"{scan_id} n'est pas un scan simulé")
    return doc_id_de_numero(n - DECALAGE_SCAN)


def boite_xywh(boite: dict[str, Any]) -> list[float]:
    """Boîte du contrat (coins) -> ``[x, y, w, h]`` (cahier des charges, YOLO)."""
    return [boite["x0"], boite["y0"], boite["x1"] - boite["x0"], boite["y1"] - boite["y0"]]


def boite_contrat(classe: str, xywh: list[float], confiance: float | None = None) -> dict[str, Any]:
    """``[x, y, w, h]`` et classe (minuscules ou contrat) -> boîte du contrat."""
    nom = VERS_CONTRAT.get(classe, classe)
    if nom not in CLASSES_ZONES:
        raise ValueError(f"classe inconnue : {classe!r}")
    x, y, w, h = (float(v) for v in xywh)
    boite: dict[str, Any] = {
        "classe": nom,
        "x0": round(max(0.0, x), 2),
        "y0": round(max(0.0, y), 2),
        "x1": round(max(0.0, x + w), 2),
        "y1": round(max(0.0, y + h), 2),
    }
    if confiance is not None:
        boite["confiance"] = round(float(confiance), 4)
    return boite


@dataclass(frozen=True)
class DocumentCorpus:
    """Un document du développement, tel que tous les travaux de l'axe 1 le voient."""

    doc_id: str
    label: str
    type_pdf: str
    sous_type: str
    annee: int
    groupe: str
    pli: int
    split: str
    pdf: Path
    page1: Path
    largeur: int
    hauteur: int
    sha256_page1: str
    boites: tuple[dict[str, Any], ...] = ()
    champs: dict[str, Any] = field(default_factory=dict)

    @property
    def cible(self) -> int:
        return int(self.label == "memoire")


def lire_decoupage(config: Configuration) -> dict[str, Any]:
    return lire_json(config.chemin("decoupages") / "decoupage.json")


def charger_corpus(config: Configuration | None = None) -> list[DocumentCorpus]:
    """Documents du développement (jamais le test), triés par identifiant."""
    config = config or charger_configuration()
    decoupage = lire_decoupage(config)
    autorises = set(decoupage["developpement"])
    pli_validation = int(decoupage.get("validation_pli", 0))
    documents = lire_json(config.chemin("manifeste"), schema="documents")["documents"]
    intrus = [d["doc_id"] for d in documents if d["doc_id"] not in autorises]
    if intrus:
        raise RuntimeError(f"documents hors développement dans le manifeste de travail : {intrus[:5]}")
    annotations = {}
    chemin_annotations = config.chemin("annotations")
    if chemin_annotations.exists():
        annotations = {a["doc_id"]: a for a in lire_json(chemin_annotations, schema="annotations")["annotations"]}
    sortie = []
    for d in sorted(documents, key=lambda x: x["doc_id"]):
        page = d["pages"][0]
        pli = int(decoupage["plis"][d["doc_id"]])
        annotation = annotations.get(d["doc_id"], {})
        sortie.append(
            DocumentCorpus(
                doc_id=verifier_doc_id(d["doc_id"]),
                label=d["label"],
                type_pdf=d["type_pdf"],
                sous_type=d["sous_type"],
                annee=int(d["annee"]),
                groupe=d.get("groupe", d["doc_id"]),
                pli=pli,
                split="validation" if pli == pli_validation else "entrainement",
                pdf=config.racine_donnees / d["fichier"],
                page1=config.racine_donnees / page["image"],
                largeur=int(page["largeur"]),
                hauteur=int(page["hauteur"]),
                sha256_page1=page["sha256"],
                boites=tuple(annotation.get("boites", ())),
                champs=dict(annotation.get("champs", {})),
            )
        )
    return sortie


def du_split(documents: list[DocumentCorpus], split: str) -> list[DocumentCorpus]:
    if split not in SPLITS:
        raise ValueError(f"split inconnu : {split!r} (attendu : {', '.join(SPLITS)})")
    return [d for d in documents if d.split == split]
