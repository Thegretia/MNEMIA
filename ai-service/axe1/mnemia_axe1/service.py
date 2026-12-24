"""Pipeline de l'axe 1 en service : un document en mémoire, un résultat en mémoire.

Rien n'est écrit sur disque hors d'un dossier temporaire supprimé à la fin de chaque appel : ni catalogue, ni registre
d'identifiants, ni file de vérification. Les modèles sont chargés une fois par processus.
"""

from __future__ import annotations

import re
import shutil
import tempfile
import threading
import time
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

import pypdfium2 as pdfium
import pytesseract
import torch
from PIL import Image, UnidentifiedImageError

from commun.config import Configuration, charger_configuration
from commun.delai import DelaiDepasse, limiter
from commun.images import image_en_pdf, ouvrir_image
from commun.journalisation import configurer_journal
from commun.photo import REFUS, charger_seuils, controler, rectifier
from integration_recette.pipeline import (
    ModelesCharges,
    charger_version,
    traiter_document,
    version_de_secours,
    version_publiee_par_defaut,
)
from mnemia_axe1.filiere import trouver_filiere
from mnemia_axe1.lecture import annee_citee, lire_pages, texte_couverture
from mnemia_axe1.resultat import FAILED, SOURCES, DocumentError, TechnicalError, construire, vide

DELAI_MAX_S = 120.0
IDENTIFIANT = re.compile(r"[A-Za-z0-9._-]{1,128}")
# 5 000 points : près de six fois le grand côté d'un A4. Au-delà, le rendu d'une page demanderait des gigaoctets.
COTE_PAGE_MAX_PT = 5000.0
PIXELS_IMAGE_MAX = 60_000_000
LANGUES_REQUISES = ("fra", "osd")
SIGNATURE_PDF = b"%PDF-"
SIGNATURES_IMAGES = (b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n")
journal = configurer_journal("mnemia_axe1")


class ServiceAxe1:
    """Une instance par processus : voir ``get_service``. Les appels simultanés passent un par un."""

    def __init__(self, config: Configuration | None = None, version: str | None = None, max_seconds: float | None = DELAI_MAX_S) -> None:
        self.config = config or charger_configuration()
        self.max_seconds = max_seconds
        self._verifier_tesseract()
        nom = version or version_publiee_par_defaut(self.config)
        try:
            torch.set_num_threads(1)
            self.modeles = charger_version(self.config, nom, "publiee")
        except Exception as erreur:
            raise TechnicalError(f"chargement de {nom} impossible : {type(erreur).__name__}") from erreur
        self._nom_secours = version_de_secours(self.config, self.modeles.version) if version is None else None
        self._secours: ModelesCharges | None = None
        self._seuils_photo = charger_seuils()
        # PDFium ne supporte pas les appels simultanés dans un même processus.
        self._verrou = threading.Lock()

    @staticmethod
    def _verifier_tesseract() -> None:
        try:
            langues = pytesseract.get_languages(config="")
        except (pytesseract.TesseractNotFoundError, OSError) as erreur:
            raise TechnicalError("Tesseract est introuvable") from erreur
        manquantes = [langue for langue in LANGUES_REQUISES if langue not in langues]
        if manquantes:
            raise TechnicalError(f"données Tesseract absentes : {', '.join(manquantes)}")

    def info(self) -> dict[str, Any]:
        """Versions chargées, pour un contrôle de santé ou un journal de démarrage."""
        return {**self._versions(self.modeles, False), "fallback_version": self._nom_secours}

    def _versions(self, modeles: ModelesCharges, secours: bool) -> dict[str, Any]:
        return {"pipeline": modeles.version, "fallback_used": secours, "detection": modeles.detecteur.nom, "ocr": modeles.moteur.nom}

    def process(
        self,
        source: bytes | Path,
        *,
        filename: str = "",
        identifier: object = "document",
        programs: Iterable[Mapping[str, str]] = (),
    ) -> dict[str, Any]:
        """Classe le document et lit ses champs.

        ``source`` : octets du fichier ou chemin. ``identifier`` : identifiant de l'appelant, un UUID par exemple ; il
        n'apparaît que dans les journaux. ``filename`` n'est jamais journalisé. ``programs`` : filières actives,
        ``[{"code": ..., "name": ...}]``. Lève ``TechnicalError`` quand une nouvelle tentative peut réussir ; un document
        en cause rend ``status = "failed"`` avec son ``error_code``."""
        nom = _identifiant(identifier)
        depart = time.perf_counter()
        with self._verrou, tempfile.TemporaryDirectory(prefix="mnemia-axe1-") as dossier, limiter(self.max_seconds):
            try:
                resultat = self._traiter(source, nom, Path(dossier), list(programs))
            except DocumentError as erreur:
                resultat = self._echec(erreur)
            except DelaiDepasse:
                resultat = self._echec(DocumentError("processing_timeout", "Le document demande trop de temps de lecture."))
            except TechnicalError:
                raise
            except Exception as erreur:
                raise TechnicalError(f"{type(erreur).__name__} pendant le traitement") from erreur
        resultat["timings"]["total_seconds"] = round(time.perf_counter() - depart, 3)
        journal.info("%s : %s en %.1f s", nom, resultat["error_code"] or resultat["status"], resultat["timings"]["total_seconds"])
        return resultat

    def read_pages(self, source: bytes | Path, *, identifier: object = "document", max_seconds: float | None = 1800.0) -> dict[str, Any]:
        """Texte page par page, natif ou par OCR, au format d'``IndexPagesRequest`` (route ``index-pages`` du chatbot).

        L'OCR d'un mémoire scanné entier prend plusieurs minutes : à lancer dans une tâche à part, avec son délai."""
        nom = _identifiant(identifier)
        with self._verrou, tempfile.TemporaryDirectory(prefix="mnemia-axe1-") as dossier, limiter(max_seconds):
            try:
                pdf, _ = self._preparer(source, Path(dossier))
                pages = lire_pages(pdf, self.modeles.extraction)
            except (DocumentError, TechnicalError):
                raise
            except DelaiDepasse as erreur:
                raise DocumentError("processing_timeout", "Le document demande trop de temps de lecture.") from erreur
            except Exception as erreur:
                raise TechnicalError(f"{type(erreur).__name__} pendant la lecture des pages") from erreur
        journal.info("%s : %d pages lues, dont %d par OCR", nom, len(pages), sum(p["source"] == "ocr" for p in pages))
        return {
            "pages": [{"page_number": p["page_number"], "text": p["text"]} for p in pages],
            "model_versions": {"pipeline": self.modeles.version, "ocr": self.modeles.moteur.nom},
            "details": [{k: p[k] for k in ("page_number", "source", "confidence")} for p in pages],
        }

    def read_cover(self, source: bytes | Path) -> dict[str, Any]:
        """Page de garde seule, pour la recherche par page : ``{"texte": ..., "annee": ...}``, comme ``lire_page`` du backend."""
        with self._verrou, tempfile.TemporaryDirectory(prefix="mnemia-axe1-") as dossier, limiter(self.max_seconds):
            try:
                pdf, _ = self._preparer(source, Path(dossier))
                texte = texte_couverture(pdf, self.modeles)
            except (DocumentError, TechnicalError):
                raise
            except DelaiDepasse as erreur:
                raise DocumentError("processing_timeout", "La page demande trop de temps de lecture.") from erreur
            except Exception as erreur:
                raise TechnicalError(f"{type(erreur).__name__} pendant la lecture de la page") from erreur
        return {"texte": texte, "annee": annee_citee(texte)}

    def _echec(self, erreur: DocumentError) -> dict[str, Any]:
        resultat = vide(FAILED, erreur.code, erreur.message, self._versions(self.modeles, False))
        if erreur.details:
            resultat["document"].update(erreur.details)
        return resultat

    def _traiter(self, source: bytes | Path, nom: str, dossier: Path, programmes: list[Mapping[str, str]]) -> dict[str, Any]:
        pdf, photo = self._preparer(source, dossier)
        modeles, secours = self.modeles, False
        try:
            resultat = traiter_document("document", pdf, modeles, self.config, dossier, None)
        except DelaiDepasse:
            raise
        except Exception as erreur:
            if self._nom_secours is None:
                raise
            journal.warning("%s : %s en échec (%s), repris par %s", nom, modeles.version, type(erreur).__name__, self._nom_secours)
            if self._secours is None:
                self._secours = charger_version(self.config, self._nom_secours, "publiee")
            modeles, secours = self._secours, True
            resultat = traiter_document("document", pdf, modeles, self.config, dossier, None)
        support = "photo" if photo else {"numerique": "digital_pdf", "scan": "scanned_pdf"}[resultat["type_pdf"]]
        document = {
            "support": support,
            "page_count": resultat["nb_pages"],
            "page_rotation": resultat["couverture"]["rotation"],
            "image_quality": photo,
            "text_source": SOURCES.get(resultat["extraction"]["source"]) if resultat["extraction"] else None,
        }
        filiere = None
        if programmes and resultat["extraction"] is not None:
            filiere = trouver_filiere(texte_couverture(pdf, modeles, resultat["couverture"]["rotation"]), programmes)
        sortie = construire(resultat, self._versions(modeles, secours), document, filiere)
        sortie["timings"]["cpu_seconds"] = {etape: round(duree, 3) for etape, duree in resultat["etapes_cpu_s"].items()}
        return sortie

    def _preparer(self, source: bytes | Path, dossier: Path) -> tuple[Path, dict[str, Any] | None]:
        """PDF prêt à lire et, pour une photo, son contrôle de qualité. Le format vient des octets, jamais du nom."""
        entree = dossier / "entree"
        if isinstance(source, Path):
            shutil.copyfile(source, entree)
        else:
            entree.write_bytes(source)
        with entree.open("rb") as flux:
            debut = flux.read(1024)
        if SIGNATURE_PDF in debut:
            pdf = entree.rename(dossier / "document.pdf")
            _controler_pdf(pdf)
            return pdf, None
        if debut.startswith(SIGNATURES_IMAGES):
            return self._preparer_photo(entree, dossier)
        raise DocumentError("unsupported_type", "Seuls les fichiers PDF, JPG et PNG sont acceptés.")

    def _preparer_photo(self, entree: Path, dossier: Path) -> tuple[Path, dict[str, Any]]:
        try:
            with Image.open(entree) as apercu:
                if apercu.width * apercu.height > PIXELS_IMAGE_MAX:
                    raise DocumentError("image_too_large", "L’image dépasse 60 millions de pixels.")
            image = ouvrir_image(entree)
        except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError) as erreur:
            raise DocumentError("unreadable_image", "Le fichier n’est pas une image lisible.") from erreur
        page = rectifier(image, self._seuils_photo)
        controle = controler(max(image.size), page, self._seuils_photo)
        qualite = {
            "decision": {"accepte": "accepted", "avertissement": "warning", "refus": "rejected"}[controle["decision"]],
            "straightened": controle["page_redressee"],
            "measures": {nom: m["valeur"] for nom, m in controle["mesures"].items()},
            "reasons": [{"criterion": m["critere"], "message": m["message"], "advice": m["conseil"]} for m in controle["motifs"]],
        }
        if controle["decision"] == REFUS:
            refus = next(m for m in controle["motifs"] if m["verdict"] == REFUS)
            raise DocumentError(
                "image_quality", f"{refus['message']} {refus['conseil']}", {"support": "photo", "page_count": 1, "image_quality": qualite}
            )
        return image_en_pdf(page.image, dossier / "document.pdf"), qualite


def _identifiant(valeur: object) -> str:
    nom = str(valeur)
    if not IDENTIFIANT.fullmatch(nom):
        raise ValueError("identifiant attendu : lettres, chiffres, point, tiret ou souligné, 128 caractères au plus")
    return nom


def _controler_pdf(chemin: Path) -> None:
    """Refuse un PDF illisible, chiffré, vide ou dont une page est démesurée. Mêmes codes que le backend."""
    try:
        document = pdfium.PdfDocument(chemin.read_bytes())
    except pdfium.PdfiumError as erreur:
        if "password" in str(erreur).lower():
            raise DocumentError("encrypted_pdf", "Le PDF est chiffré et ne peut pas être lu.") from erreur
        raise DocumentError("unreadable_pdf", "Le fichier n’est pas un PDF lisible.") from erreur
    try:
        if len(document) == 0:
            raise DocumentError("empty_pdf", "Le PDF ne contient aucune page.")
        try:
            cotes = [max(document.get_page_size(i)) for i in range(len(document))]
        except pdfium.PdfiumError as erreur:
            raise DocumentError("unreadable_pdf", "Le fichier n’est pas un PDF lisible.") from erreur
        if max(cotes) > COTE_PAGE_MAX_PT:
            raise DocumentError("page_too_large", "Les dimensions des pages du PDF dépassent la limite acceptée.")
    finally:
        document.close()


_instance: ServiceAxe1 | None = None
_verrou_instance = threading.Lock()


def get_service(version: str | None = None) -> ServiceAxe1:
    """Service du processus, chargé une fois, avec la version publiée demandée si elle est précisée."""
    global _instance
    with _verrou_instance:
        if _instance is None:
            _instance = ServiceAxe1() if version is None else ServiceAxe1(version=version)
        elif version is not None and _instance.modeles.version != version:
            raise TechnicalError(
                f"le processus a déjà chargé {_instance.modeles.version}, pas {version}"
            )
    return _instance


__all__ = ["DocumentError", "ServiceAxe1", "TechnicalError", "get_service"]
