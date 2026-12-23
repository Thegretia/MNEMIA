"""Détecteur des 4 zones, robuste aux entrées réelles : PDF, image, photo.

Utilisation en bibliothèque (c'est ce que memoires_modele.detecter() appellera) :

    from detecteur import Detecteur, charger_page
    det = Detecteur("weights/detecteur_yolov8n.pt", seuils="configs/seuils_detecteur.json")
    page = charger_page("memoire.pdf")          # ou .png/.jpg ; numpy RGB uint8
    boites = det.detecter(page.image)           # list[Boite], au plus une par classe

Toutes les erreurs prévisibles lèvent EntreeInvalide (fichier, format, page) ou
ModeleInvalide (poids, classes, seuils), avec un message en français : l'appelant
(predict.py, pipeline 2.3) décide de continuer ou d'arrêter.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from common import CLASSES

from sous_axe_1_3_detection.format_yolo.regles_boites import nom_canonique  # noqa: E402

DPI_RENDU = 200                       # contrat : page rendue à 200 dpi
COTE_MIN = 64                         # en dessous, l'image n'est pas une page exploitable
PIXELS_MAX = 12_000 * 12_000          # garde-fou contre les images gigantesques ou piégées
EXT_IMAGES = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"}
Image.MAX_IMAGE_PIXELS = PIXELS_MAX


class EntreeInvalide(ValueError):
    """Le document ne peut pas être lu comme une page."""


class ModeleInvalide(RuntimeError):
    """Poids, classes ou seuils inutilisables."""


def sha256_fichier(chemin: Path) -> str:
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def fichier_empreinte(poids: Path) -> Path:
    return poids.with_name(poids.name + ".sha256")


def ecrire_empreinte(poids: Path) -> str:
    """Écrit `<poids>.sha256` à l'entraînement ; `Detecteur` la relit avant de charger les poids."""
    empreinte = sha256_fichier(poids)
    fichier_empreinte(poids).write_text(empreinte + "\n", encoding="utf-8")
    return empreinte


def verifier_empreinte(poids: Path, attendu: str | None = None) -> None:
    """Un .pt est un pickle : YOLO() exécuterait du code arbitraire. On vérifie le SHA-256 avant.

    L'empreinte attendue vient de l'argument, sinon de `<poids>.sha256`, sinon du champ `sha256`
    du `<poids>.json` écrit par train_yolo.py. Absente ou différente : refus.
    """
    if attendu is None:
        fichier = fichier_empreinte(poids)
        if fichier.is_file():
            contenu = fichier.read_text(encoding="utf-8").split()
            attendu = contenu[0] if contenu else None
        else:
            meta = poids.with_suffix(".json")
            if meta.is_file():
                try:
                    attendu = json.loads(meta.read_text(encoding="utf-8")).get("sha256")
                except (OSError, ValueError, AttributeError):
                    attendu = None
    if not isinstance(attendu, str) or not attendu.strip():
        raise ModeleInvalide(f"empreinte SHA-256 absente pour {poids.name} : poids non vérifiables, chargement refusé")
    if not hmac.compare_digest(sha256_fichier(poids), attendu.strip().lower()):
        raise ModeleInvalide(f"{poids.name} ne correspond pas à son empreinte SHA-256 : chargement refusé")


@dataclass(frozen=True)
class Boite:
    label: str
    bbox: tuple[int, int, int, int]   # [x, y, w, h] en pixels de la page
    score: float

    def to_dict(self) -> dict:
        return {"label": self.label, "bbox": list(self.bbox), "score": round(self.score, 4)}


@dataclass
class Page:
    image: np.ndarray                 # RGB uint8, H x W x 3
    source: str
    page: int = 1                     # numéro de page dans le PDF (1 pour une image)
    nb_pages: int = 1
    avertissements: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------- entrée

def _vers_rgb(im: Image.Image, avert: list[str]) -> np.ndarray:
    im = ImageOps.exif_transpose(im)  # photo de téléphone : applique l'orientation EXIF
    if im.mode in ("I;16", "I;16B", "I;16L", "I"):
        arr = np.asarray(im, dtype=np.float32)
        arr = 255 * (arr - arr.min()) / max(float(arr.max() - arr.min()), 1.0)
        im = Image.fromarray(arr.astype(np.uint8))
        avert.append("image 16 bits ramenée à 8 bits")
    if im.mode in ("RGBA", "LA", "PA") or (im.mode == "P" and "transparency" in im.info):
        fond = Image.new("RGB", im.size, (255, 255, 255))
        fond.paste(im.convert("RGBA"), mask=im.convert("RGBA").getchannel("A"))
        im = fond
    return np.asarray(im.convert("RGB"), dtype=np.uint8).copy()


def _verifier_taille(arr: np.ndarray, source: str) -> None:
    h, w = arr.shape[:2]
    if min(h, w) < COTE_MIN:
        raise EntreeInvalide(f"{source} : image trop petite ({w}x{h} px, minimum {COTE_MIN})")
    if float(arr.std()) < 1.0:
        raise EntreeInvalide(f"{source} : page uniforme (blanche ou noire), rien à détecter")


def charger_page(chemin: str | Path, page: int = 1, dpi: int = DPI_RENDU) -> Page:
    """Charge un PDF (page choisie, rendue à `dpi`) ou une image, en RGB uint8."""
    p = Path(chemin)
    if not p.exists():
        raise EntreeInvalide(f"{p} : fichier introuvable")
    if not p.is_file():
        raise EntreeInvalide(f"{p} : ce n'est pas un fichier")
    if p.stat().st_size == 0:
        raise EntreeInvalide(f"{p} : fichier vide (0 octet)")
    avert: list[str] = []

    with open(p, "rb") as f:
        entete = f.read(5)
    if entete == b"%PDF-" or p.suffix.lower() == ".pdf":
        try:
            import pypdfium2 as pdfium
        except ImportError as e:  # pragma: no cover
            raise EntreeInvalide("pypdfium2 manque : pip install pypdfium2") from e
        try:
            doc = pdfium.PdfDocument(str(p))
        except pdfium.PdfiumError as e:
            msg = str(e).lower()
            if "password" in msg:
                raise EntreeInvalide(f"{p} : PDF protégé par mot de passe") from e
            raise EntreeInvalide(f"{p} : PDF illisible ou corrompu ({e})") from e
        try:
            n = len(doc)
            if n == 0:
                raise EntreeInvalide(f"{p} : PDF sans page")
            if not 1 <= page <= n:
                raise EntreeInvalide(f"{p} : page {page} demandée, le PDF en a {n}")
            pg = doc[page - 1]
            w_pt, h_pt = pg.get_size()
            if w_pt * dpi / 72 * h_pt * dpi / 72 > PIXELS_MAX:
                dpi = int(72 * (PIXELS_MAX / (w_pt * h_pt)) ** 0.5)
                avert.append(f"page très grande : rendue à {dpi} dpi au lieu de {DPI_RENDU}")
            arr = _vers_rgb(pg.render(scale=dpi / 72).to_pil(), avert)
        finally:
            doc.close()
        _verifier_taille(arr, f"{p} p.{page}")
        return Page(arr, str(p), page, n, avert)

    if p.suffix.lower() not in EXT_IMAGES:
        avert.append(f"extension {p.suffix or '(aucune)'} inhabituelle, lecture tentée comme image")
    try:
        with Image.open(p) as im:
            n = getattr(im, "n_frames", 1)
            if n > 1:
                if not 1 <= page <= n:
                    raise EntreeInvalide(f"{p} : page {page} demandée, le TIFF en a {n}")
                im.seek(page - 1)
            elif page != 1:
                raise EntreeInvalide(f"{p} : une image n'a qu'une page (page {page} demandée)")
            im.load()
            arr = _vers_rgb(im, avert)
    except EntreeInvalide:
        raise
    except Image.DecompressionBombError as e:
        raise EntreeInvalide(f"{p} : image trop grande (> {PIXELS_MAX} pixels)") from e
    except (UnidentifiedImageError, OSError, SyntaxError, ImportError) as e:
        # ImportError : un greffon de Pillow (ex. HEIF ajouté par ultralytics) absent pour ce format
        raise EntreeInvalide(f"{p} : image illisible ou tronquée ({type(e).__name__})") from e
    _verifier_taille(arr, str(p))
    return Page(arr, str(p), page, n, avert)


# --------------------------------------------------------------------------- modèle

def charger_seuils(source: str | Path | dict | None) -> dict[str, float]:
    if source is None:
        return {}
    if isinstance(source, (str, Path)):
        try:
            source = json.loads(Path(source).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            raise ModeleInvalide(f"seuils illisibles : {e}") from e
    inconnues = set(source) - set(CLASSES)
    if inconnues:
        raise ModeleInvalide(f"seuils : classes inconnues {sorted(inconnues)}")
    seuils = {}
    for k, v in source.items():
        if not isinstance(v, (int, float)) or not 0.0 <= v <= 1.0:
            raise ModeleInvalide(f"seuil de « {k} » invalide : {v!r} (attendu entre 0 et 1)")
        seuils[k] = float(v)
    return seuils


def meilleure_boite_par_classe(xyxy, cls, conf, largeur: int, hauteur: int,
                               seuils: dict[str, float]) -> list[Boite]:
    """Post-traitement du contrat : une boîte par classe (la meilleure), bornée à l'image."""
    meilleures: dict[str, Boite] = {}
    for (x0, y0, x1, y1), c, s in zip(xyxy, cls, conf):
        c = int(c)
        if not 0 <= c < len(CLASSES) or not np.isfinite([x0, y0, x1, y1, s]).all():
            continue
        x0, x1 = sorted((min(max(x0, 0.0), largeur), min(max(x1, 0.0), largeur)))
        y0, y1 = sorted((min(max(y0, 0.0), hauteur), min(max(y1, 0.0), hauteur)))
        w, h = int(round(x1 - x0)), int(round(y1 - y0))
        if w < 1 or h < 1:
            continue
        label = CLASSES[c]
        if label not in meilleures or s > meilleures[label].score:
            meilleures[label] = Boite(label, (int(round(x0)), int(round(y0)), w, h), float(s))
    return [b for lab in CLASSES if (b := meilleures.get(lab)) and b.score >= seuils.get(lab, 0.0)]


class Detecteur:
    def __init__(self, poids: str | Path | None = None, seuils=None, imgsz: int = 640,
                 device: str = "cpu", version: str = "v0", modele=None, empreinte: str | None = None):
        """`modele` permet d'injecter un objet compatible (tests) ; sinon YOLO(poids), après contrôle SHA-256."""
        self.seuils = charger_seuils(seuils)
        self.imgsz, self.device, self.version = imgsz, device, version
        if modele is None:
            if poids is None or not Path(poids).is_file():
                raise ModeleInvalide(f"poids introuvables : {poids}")
            verifier_empreinte(Path(poids), empreinte)
            try:
                from ultralytics import YOLO
                modele = YOLO(str(poids))
            except Exception as e:  # noqa: BLE001 : fichier corrompu, mauvaise version…
                raise ModeleInvalide(f"poids illisibles ({poids}) : {e}") from e
        noms = getattr(modele, "names", None)
        if noms is not None:
            noms = [noms[i] for i in sorted(noms)] if isinstance(noms, dict) else list(noms)
            if [nom_canonique(str(n)) for n in noms] != [nom_canonique(n) for n in CLASSES]:
                raise ModeleInvalide(f"classes du modèle {noms} ≠ classes attendues {CLASSES}")
        self.modele = modele

    def _brut(self, image: np.ndarray):
        r = self.modele.predict(image[:, :, ::-1], imgsz=self.imgsz, conf=0.001, iou=0.5,
                                device=self.device, verbose=False)[0]  # ultralytics attend du BGR
        b = r.boxes
        return b.xyxy.tolist(), b.cls.tolist(), b.conf.tolist()

    def detecter(self, image: np.ndarray, seuils: dict[str, float] | None = None) -> list[Boite]:
        if not isinstance(image, np.ndarray) or image.ndim != 3 or image.shape[2] != 3:
            raise EntreeInvalide("image attendue : tableau numpy H x W x 3 (RGB)")
        if image.dtype != np.uint8:
            image = np.clip(image, 0, 255).astype(np.uint8)
        h, w = image.shape[:2]
        s = self.seuils if seuils is None else seuils
        return meilleure_boite_par_classe(*self._brut(image), w, h, s)

    def detecter_orientation(self, image: np.ndarray) -> tuple[list[Boite], int]:
        """Essaie 0/90/180/270° et garde l'orientation la plus convaincante (photos tournées).
        Renvoie les boîtes dans le repère de l'image TOURNÉE et l'angle appliqué (sens antihoraire)."""
        meilleur = ([], 0, -1.0)
        for k in range(4):
            img = np.ascontiguousarray(np.rot90(image, k))
            boites = self.detecter(img, seuils={})
            total = sum(b.score for b in boites)
            if total > meilleur[2]:
                meilleur = (boites, 90 * k, total)
        img = np.ascontiguousarray(np.rot90(image, meilleur[1] // 90))
        return self.detecter(img), meilleur[1]


def chronometre(f, *a, **k):
    t0 = time.perf_counter()
    r = f(*a, **k)
    return r, time.perf_counter() - t0
