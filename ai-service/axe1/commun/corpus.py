"""Lecture unique du corpus de développement pour les travaux de l'axe 1.

Tous les modules qui consomment le corpus synthétique (index, pipeline image, branche
MobileNetV3, scans simulés, jeu YOLO) passent par ce module. Il garantit trois choses :

1. un seul format d'identifiant, ``MNM-XXXXXX`` (six chiffres), celui du contrat ;
2. le découpage de l'équipe (``decoupage.json``) : pli 0 = validation, plis 1 à 4 =
   entraînement ; le test scellé n'est jamais lu ;
3. un seul repère pour les boîtes : pixels de la page 1 rendue au ``dpi_rendu``,
   coins ``x0, y0, x1, y1`` et classes ``THEME``, ``AUTEURS``, ``ENCADRANTS``, ``ANNEE``.

Plages d'identifiants réservées (toutes au format du contrat) :

* ``MNM-000001`` à ``MNM-199999`` : corpus principal (``construire_corpus``) ;
* ``MNM-200001`` à ``MNM-299999`` : lots synthétiques nommés (exemples, lots d'annotation, générateurs
  de couvertures) : lot ``LL`` (0 à 99), rang ``n`` (1 à 999) -> 200000 + 1000 x LL + n (``id_lot``) ;
* ``MNM-300001`` à ``MNM-349999`` : PDF de démonstration (``generer_pdf_demo``) ;
* ``MNM-350001`` à ``MNM-399999`` : pages jouets du sous-axe 1.3 (``yolo/make_toy_dataset``) ;
* ``MNM-400001`` à ``MNM-499999`` : documents réels, numérotés par un registre privé (hors Git) qui
  associe chaque SHA-256 à son identifiant (``RegistreIdentifiants``) ;
* ``MNM-500001`` à ``MNM-899999`` : scans simulés d'un document synthétique, identifiant source + 500000
  (``simuler_scans``). Un document réel n'a jamais de scan simulé.

Lots nommés (``LOTS``) : 0 = couvertures d'exemple, 1 = lot60, 2 = lot60b, 3 = lot témoin 1.3,
10 = couvertures générées (``couvertures_synthetiques``), 11 = documents « autre » provisoires.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from commun.config import Configuration, charger_configuration
from commun.contrats import CLASSES_ZONES
from commun.fichiers_json import lire_json

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None  # type: ignore[assignment]

# Registre privé des documents réels, à la racine des données.
FICHIER_REGISTRE = "registre_identifiants.json"
MOTIF_DOC_ID = re.compile(r"^MNM-[0-9]{6}$")
_MOTIF_DANS_NOM = re.compile(r"(MNM-[0-9]{6})")
PLAGE_CORPUS = (1, 199_999)
PLAGE_LOTS = (200_001, 299_999)
PLAGE_DEMO = (300_001, 349_999)
PLAGE_JOUET = (350_001, 399_999)
PLAGE_REEL = (400_001, 499_999)
DECALAGE_SCAN = 500_000
LOTS = {"exemples": 0, "lot60": 1, "lot60b": 2, "lot_temoin": 3, "couvertures": 10, "autres_provisoires": 11}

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


def id_lot(lot: int | str, rang: int) -> str:
    """Identifiant du ``rang``-ième document (1 à 999) d'un lot nommé (numéro 0 à 99 ou nom de ``LOTS``)."""
    numero_lot = LOTS[lot] if isinstance(lot, str) else int(lot)
    if not 0 <= numero_lot <= 99 or not 1 <= rang <= 999:
        raise ValueError(f"lot {lot!r} ou rang {rang} hors plage (lot 0 à 99, rang 1 à 999)")
    return doc_id_de_numero(PLAGE_LOTS[0] - 1 + 1000 * numero_lot + rang)


def plage_de(doc_id: str) -> str:
    """Nom de la plage d'un identifiant : corpus, lots, demo, jouet, reel ou scan."""
    n = numero(doc_id)
    for nom, (debut, fin) in (
        ("corpus", PLAGE_CORPUS),
        ("lots", PLAGE_LOTS),
        ("demo", PLAGE_DEMO),
        ("jouet", PLAGE_JOUET),
        ("reel", PLAGE_REEL),
    ):
        if debut <= n <= fin:
            return nom
    return "scan"


def id_scan_simule(doc_id_source: str) -> str:
    """Identifiant du scan simulé d'un document synthétique : numéro source + 500000."""
    if plage_de(doc_id_source) in ("reel", "scan"):
        raise ValueError(f"{doc_id_source} : pas de scan simulé pour un document réel ou déjà scanné")
    return doc_id_de_numero(numero(doc_id_source) + DECALAGE_SCAN)


def id_source_du_scan(scan_id: str) -> str:
    n = numero(scan_id)
    if n <= DECALAGE_SCAN:
        raise ValueError(f"{scan_id} n'est pas un scan simulé")
    return doc_id_de_numero(n - DECALAGE_SCAN)


class RegistreIdentifiants:
    """Registre privé des documents réels : SHA-256 du contenu -> ``MNM-4xxxxx``.

    Le premier contenu rencontré reçoit le premier numéro libre ; un contenu déjà vu garde son
    identifiant (deux copies exactes ont donc le même). Le fichier JSON vit dans le dossier privé,
    jamais dans Git : l'identifiant seul ne révèle ni le nom du fichier ni l'empreinte."""

    def __init__(self, chemin: Path | None) -> None:
        """``chemin`` None : registre en mémoire seulement (tests, inventaire jetable)."""
        self.chemin = Path(chemin) if chemin is not None else None
        self.par_sha: dict[str, str] = {}
        if self.chemin is not None and self.chemin.exists():
            contenu = json.loads(self.chemin.read_text(encoding="utf-8"))
            self.par_sha = dict(contenu["identifiants"])
        for doc_id in self.par_sha.values():
            if plage_de(doc_id) != "reel":
                raise ValueError(f"registre {self.chemin} : {doc_id} hors de la plage réelle")
        if len(set(self.par_sha.values())) != len(self.par_sha):
            raise ValueError(f"registre {self.chemin} : un identifiant est attribué à deux contenus")

    def identifiant(self, sha256: str) -> str:
        if not re.fullmatch(r"[0-9a-f]{64}", sha256):
            raise ValueError("empreinte SHA-256 attendue (64 caractères hexadécimaux)")
        if sha256 not in self.par_sha:
            suivant = max((numero(i) for i in self.par_sha.values()), default=PLAGE_REEL[0] - 1) + 1
            if suivant > PLAGE_REEL[1]:
                raise ValueError("plage des documents réels épuisée")
            self.par_sha[sha256] = doc_id_de_numero(suivant)
        return self.par_sha[sha256]

    @classmethod
    def reserver(cls, chemin: Path, empreintes: Iterable[str]) -> RegistreIdentifiants:
        """Attribue et écrit aussitôt les identifiants de ``empreintes``, sous verrou.

        Pour un service qui traite plusieurs envois à la fois : le registre est relu une fois le verrou obtenu, puis
        remplacé d'un seul geste. Sous Windows, sans ``fcntl``, un seul traitement à la fois est supposé."""
        chemin.parent.mkdir(parents=True, exist_ok=True)
        with chemin.with_suffix(".verrou").open("w") as verrou:
            if fcntl is not None:
                fcntl.flock(verrou, fcntl.LOCK_EX)
            registre = cls(chemin)
            connus = len(registre.par_sha)
            for sha in empreintes:
                registre.identifiant(sha)
            if len(registre.par_sha) != connus:
                provisoire = chemin.with_suffix(".provisoire")
                cls._ecrire(provisoire, registre.par_sha)
                provisoire.replace(chemin)
        return registre

    def sha_de(self, doc_id: str) -> str | None:
        return next((sha for sha, i in self.par_sha.items() if i == doc_id), None)

    def enregistrer(self) -> None:
        if self.chemin is None:
            raise ValueError("registre en mémoire : aucun fichier où l'enregistrer")
        self.chemin.parent.mkdir(parents=True, exist_ok=True)
        self._ecrire(self.chemin, self.par_sha)

    @staticmethod
    def _ecrire(chemin: Path, par_sha: dict[str, str]) -> None:
        contenu = {
            "plage": [doc_id_de_numero(PLAGE_REEL[0]), doc_id_de_numero(PLAGE_REEL[1])],
            "identifiants": dict(sorted(par_sha.items(), key=lambda kv: kv[1])),
        }
        chemin.write_text(json.dumps(contenu, indent=1) + "\n", encoding="utf-8")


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
