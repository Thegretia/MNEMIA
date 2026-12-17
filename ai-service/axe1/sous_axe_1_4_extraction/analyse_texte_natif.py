"""
analyse_corpus_v2.py (v2.1) - Typologie "texte natif" de TOUT le corpus.

Ce que fait le script, dans l'ordre :
  1. Extrait tous les ZIP (y compris imbriqués), sans refaire ceux déjà extraits.
  2. Liste TOUS les fichiers de tous les sous-dossiers.
  3. Calcule l'empreinte (SHA-256) de chaque fichier -> repère les doublons.
  4. COMBINE tous les PDF uniques dans un seul dossier (corpus_combine), avec un
     identifiant unique par fichier et un manifeste (nouveau nom <-> chemin d'origine).
  5. Analyse CHAQUE PAGE de CHAQUE PDF (texte, images, lisibilité, texte invisible...).
  6. Classe chaque PDF :
        natif | mixte_natif_scan | scan_avec_ocr | scan_pur | non_identifie
     Tout PDF dont le type ne peut pas être établi avec certitude va dans
     "non_identifie", avec la RAISON, et une copie dans le dossier a_verifier.
  7. Cherche les champs (titre, auteurs, encadrants, année) sur les pages de couverture,
     et résumé / mots-clés / sommaire sur TOUTES les pages.
  8. Écrit les CSV et un résumé chiffré.

Usage :
  pip install pymupdf
  python scripts\\analyse_corpus_v2.py --src "DONNEES" --out "resultats_v2"
Options utiles :
  --combine-dir D:\\corpus_combine   (mettre les copies sur un autre disque)
  --no-combine                       (ne pas copier les PDF)
  --avec-images                      (copier aussi les JPG/PNG dans corpus_combine\\images)
  --vignettes                        (image de la page 1 des non_identifie, pour un coup d'oeil rapide)
"""
import argparse
import csv
import hashlib
import os
import random
import re
import shutil
import time
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import pymupdf  # PyMuPDF

pymupdf.TOOLS.mupdf_display_errors(False)  # les avertissements sont enregistrés par fichier

# ----------------------------------------------------------------------------
# Paramètres (modifiables)
# ----------------------------------------------------------------------------
MIN_CHARS = 50           # une page avec moins de caractères n'a "pas de texte"
IMG_COVER = 0.80         # image couvrant >= 80 % de la page = page "image pleine"
LISIBLE_MIN = 0.60       # part de caractères "normaux" sous laquelle le texte est illisible
DOMINANT = 0.90          # part de pages nécessaire pour trancher nettement
PAGES_COUVERTURE = 2     # pages de couverture : titre / auteurs / encadrants / année

IMAGE_EXT = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".webp"}
IGNORER_NOMS = {"thumbs.db", ".ds_store", "desktop.ini"}
IGNORER_DOSSIERS = {"__macosx", ".git"}

RE_PROD_SCAN = re.compile(
    r"camscanner|scan|ocr|abbyy|tesseract|paper\s*capture|xerox|ricoh|konica|epson|fujitsu", re.I)

RE_RESUME = re.compile(r"^\s*(r[ée]sum[ée])\s*[:\-–]?\s*$|^\s*(r[ée]sum[ée])\s*[:\-–]\s*\S", re.I | re.M)
RE_ABSTRACT = re.compile(r"^\s*(abstract|summary)\s*[:\-–]?\s*$|^\s*(abstract)\s*[:\-–]\s*\S", re.I | re.M)
RE_MOTS_CLES = re.compile(r"^\s*(mots[\s\-]*cl[ée]s|keywords?|key\s*words)\s*[:\-–]", re.I | re.M)
RE_SOMMAIRE = re.compile(
    r"^\s*(sommaire|table\s+des\s+mati[èe]res|table\s+of\s+contents)\s*$", re.I | re.M)

RE_TITRE = re.compile(r"(?:^|\n)\s*(?:titre|th[èe]me|sujet|title)\s*:\s*", re.I)
RE_AUTEUR = re.compile(
    r"(?:pr[ée]sent[ée]e?s?\s+par|r[ée]alis[ée]e?s?\s+par|r[ée]dig[ée]e?s?\s+par|"
    r"soutenu[e]?\s+par|(?:^|\n)\s*(?:auteurs?|[ée]tudiante?s?|candidat[e]?|authors?)\s*:)\s*:?\s*", re.I)
RE_ENCADRANT = re.compile(
    r"(?:encadr(?:eurs?|ants?|[ée]e?s?)\b(?:\s+(?:acad[ée]miques?|professionnels?|p[ée]dagogiques?))?|"
    r"directeur\s+de\s+(?:m[ée]moire|th[èe]se|stage)|sous\s+la\s+direction\s+de|supervis(?:eur|or)\b|tuteur\b)"
    r"\s*(?:\(s\))?\s*:?\s*", re.I)
PREFIXES = re.compile(r"^(?:M\.|Mr|Mme|Mlle|Dr\.?|Pr\.?|Prof\.?|Professeur|Ing\.?|Monsieur|Madame)\s", re.I)
RE_LABELS = re.compile(
    r"encadr|professionnel|acad[ée]mique|jury|remerciement|ann[ée]e|universit|[ée]cole|d[ée]partement|fili[èe]re", re.I)
RE_STOP_TITRE = re.compile(
    r"^(pr[ée]sent|r[ée]alis|encadr|ann[ée]e|soutenu|sous la direction|par\b|auteur|[ée]tudiant|option|fili[èe]re|"
    r"d[ée]partement|m[ée]moire|sp[ée]cialit|devant|en vue)", re.I)
TITRES_INTERDITS = re.compile(
    r"^(sommaire|table des mati|remerciement|d[ée]dicace|a ma |[àa] mon |r[ée]sum[ée]|abstract|avant[- ]propos|"
    r"liste des|introduction)", re.I)
RE_ANNEE_ACAD = re.compile(r"\b(20\d{2}\s*[-–/]\s*20\d{2})\b")
RE_ANNEE = re.compile(r"\b(199\d|20[0-3]\d)\b")


# ----------------------------------------------------------------------------
# Utilitaires
# ----------------------------------------------------------------------------
def lp(p):
    """Chemin 'long' pour Windows (> 260 caractères)."""
    s = str(Path(p).absolute())
    if os.name == "nt" and not s.startswith("\\\\?\\"):
        s = "\\\\?\\" + s
    return s


def sha256(path, bloc=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(bloc)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def nom_sur(nom, maxlen=80):
    nom = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", nom).strip(" .")
    return nom[:maxlen] if nom else "sans_nom"


def plages(nums, maxlen=120):
    """[1,2,3,7] -> '1-3,7' (numéros de pages, 1-based)."""
    if not nums:
        return ""
    nums = sorted(nums)
    out, debut, prev = [], nums[0], nums[0]
    for n in nums[1:] + [None]:
        if n is not None and n == prev + 1:
            prev = n
            continue
        out.append(str(debut) if debut == prev else f"{debut}-{prev}")
        if n is not None:
            debut = prev = n
    s = ",".join(out)
    return s if len(s) <= maxlen else s[:maxlen] + "..."


def titre_apres_etiquette(texte, maxlen=200):
    """Titre après 'Titre :' / 'Thème :' : jusqu'à 3 lignes, arrêt sur une étiquette suivante."""
    m = RE_TITRE.search("\n" + texte)
    if not m:
        return ""
    lignes = ("\n" + texte)[m.end():].split("\n")
    out = []
    for ligne in lignes[:4]:
        ligne = ligne.strip(" \t:-–")
        if not ligne:
            if out:
                break
            continue
        if out and RE_STOP_TITRE.match(ligne):
            break
        out.append(ligne)
        if len(out) == 3:
            break
    return " ".join(out)[:maxlen]


def nom_plausible(s):
    s = s.strip()
    if not s or len(s) > 90 or not s[0].isupper() or RE_LABELS.search(s):
        return False
    mots = s.split()
    if PREFIXES.match(s):
        return len(mots) >= 2
    if len(mots) < 2 or len(mots) > 9:
        return False
    return sum(1 for m in mots if m[0].isupper() or m[0].isdigit()) / len(mots) >= 0.6


def cherche_nom(texte, regex, maxlen=100):
    """Premier nom plausible qui suit une étiquette (auteur, encadrant...)."""
    for m in regex.finditer(texte):
        for ligne in texte[m.end():].split("\n")[:3]:
            ligne = ligne.strip(" \t:-–")
            if len(ligne) >= 3:
                if nom_plausible(ligne):
                    return ligne[:maxlen]
                break
    return ""


# ----------------------------------------------------------------------------
# 1. ZIP
# ----------------------------------------------------------------------------
def nom_zip(info):
    nom = info.filename
    if not info.flag_bits & 0x800:
        try:
            nom = nom.encode("cp437").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass
    return nom


def extraire_zip(zpath, dest):
    dest.mkdir(exist_ok=True)
    base = dest.resolve()
    with zipfile.ZipFile(zpath) as z:
        for info in z.infolist():
            if info.is_dir():
                continue
            cible = (base / nom_zip(info)).resolve()
            if base not in cible.parents:  # sécurité (zip slip)
                continue
            os.makedirs(lp(cible.parent), exist_ok=True)
            with z.open(info) as src, open(lp(cible), "wb") as out:
                shutil.copyfileobj(src, out)


def extraire_tous_les_zip(racine, erreurs):
    faits = set()
    while True:
        zips = [z for z in racine.rglob("*") if z.is_file() and z.suffix.lower() == ".zip" and z not in faits]
        if not zips:
            break
        for z in zips:
            faits.add(z)
            dest = z.with_name(z.stem + "_extrait")
            if dest.exists() and any(dest.iterdir()):
                print(f"[ZIP] déjà extrait : {z.name}")
                continue
            try:
                extraire_zip(z, dest)
                print(f"[ZIP] extrait : {z.name}")
            except Exception as e:
                erreurs.append((str(z), f"ZIP illisible : {e}"))
                print(f"[ZIP] ERREUR : {z.name} -> {e}")


# ----------------------------------------------------------------------------
# 2. Analyse d'une page
# ----------------------------------------------------------------------------
def couverture_images(page):
    aire = page.rect.width * page.rect.height
    infos = page.get_image_info()
    if aire <= 0 or not infos:
        return 0.0, len(infos)
    total = 0.0
    for info in infos:
        r = pymupdf.Rect(info["bbox"]) & page.rect
        total += max(r.width, 0) * max(r.height, 0)
    return min(total / aire, 1.0), len(infos)


def lisibilite(texte):
    t = re.sub(r"\s+", "", texte)
    if not t:
        return 1.0
    mauvais = sum(1 for c in t if c == "\ufffd" or "\ue000" <= c <= "\uf8ff" or ord(c) < 32)
    bons = sum(1 for c in t if c.isalnum() or c in ".,;:!?'’\"()-–—%/&@°«»…[]+=*")
    return max(0.0, min(1 - mauvais / len(t), bons / len(t)))


def part_invisible(page):
    """Part du texte rendu en mode invisible (typique d'une couche OCR sous une image)."""
    try:
        total = inv = 0
        for span in page.get_texttrace():
            n = len(span.get("chars", ()))
            total += n
            if span.get("type") == 3:
                inv += n
        return inv / total if total else 0.0
    except Exception:
        return 0.0


def analyser_page(page, producteur_scan):
    """Retourne (classe, nb_caracteres, texte, nb_images)."""
    texte = page.get_text("text") or ""
    n_car = len(texte.strip())
    couv, n_img = couverture_images(page)

    if n_car >= MIN_CHARS:
        if lisibilite(texte) < LISIBLE_MIN:
            return "illisible", n_car, texte, n_img
        if couv >= IMG_COVER and (part_invisible(page) >= 0.5 or producteur_scan):
            return "scan_ocr", n_car, texte, n_img
        return "natif", n_car, texte, n_img

    if couv >= IMG_COVER:
        return "scan", n_car, texte, n_img
    try:
        n_dessins = len(page.get_cdrawings())
    except Exception:
        n_dessins = 0
    if n_img > 0:
        return "image_partielle", n_car, texte, n_img   # image(s) sans texte, couverture < 80 %
    if n_dessins < 5:
        return "vide", n_car, texte, n_img
    if n_dessins >= 50:
        return "vectoriel", n_car, texte, n_img
    return "peu_de_texte", n_car, texte, n_img


# ----------------------------------------------------------------------------
# 3. Décision au niveau du document
# ----------------------------------------------------------------------------
def decider(cnt, n_pages, nb_polices=0):
    """Retourne (categorie, raison, confiance 0-1)."""
    n_eff = n_pages - cnt["vide"] - cnt["erreur"]
    if cnt["erreur"] >= 0.3 * n_pages:
        return "non_identifie", f"{cnt['erreur']} page(s) illisibles par MuPDF sur {n_pages}", 0.0
    if n_eff <= 0:
        return "non_identifie", "toutes les pages sont vides", 0.0
    sh = {k: cnt[k] / n_eff for k in ("natif", "scan_ocr", "scan", "image_partielle", "illisible",
                                      "vectoriel", "peu_de_texte")}
    scan_tot = sh["scan"] + sh["scan_ocr"]

    if sh["natif"] >= DOMINANT:
        return "natif", "", sh["natif"]
    if sh["scan"] >= DOMINANT:
        return "scan_pur", "", sh["scan"]
    if scan_tot >= DOMINANT:
        if sh["scan_ocr"] >= 0.5:
            return "scan_avec_ocr", "", scan_tot
        return "scan_pur", f"{sh['scan_ocr']:.0%} des pages ont une couche OCR", scan_tot
    # Document sans aucune police ni texte, avec une image sur (presque) chaque page :
    # scan dont les images ne couvrent pas toute la page (marges, bords, 2 images par page).
    if (nb_polices == 0 and sh["natif"] < 0.10 and sh["illisible"] < 0.10
            and scan_tot + sh["image_partielle"] >= DOMINANT):
        conf = scan_tot + 0.9 * sh["image_partielle"]
        cat = "scan_avec_ocr" if sh["scan_ocr"] >= 0.5 else "scan_pur"
        return cat, f"{sh['image_partielle']:.0%} des pages : image partielle sans texte ni police", conf
    if sh["natif"] >= 0.10 and scan_tot >= 0.10 and sh["natif"] + scan_tot >= 0.80:
        return "mixte_natif_scan", "", sh["natif"] + scan_tot
    if sh["natif"] >= 0.70 and scan_tot < 0.10 and sh["illisible"] < 0.10:
        return "natif", "quelques pages graphiques ou presque sans texte", sh["natif"]
    # Court document (couverture, 2 pages) : une page de texte + une page graphique
    if sh["natif"] >= 0.50 and scan_tot < 0.10 and sh["illisible"] < 0.10 and nb_polices > 0:
        return "natif", "une partie des pages est graphique (confiance limitée : peu de pages)", sh["natif"]
    if sh["illisible"] >= 0.30:
        return "non_identifie", "texte présent mais illisible (encodage ou OCR de mauvaise qualité)", sh["illisible"]
    if sh["vectoriel"] >= 0.50:
        return "non_identifie", "pages vectorielles sans texte (texte converti en courbes ?)", sh["vectoriel"]
    return "non_identifie", "signaux contradictoires entre les pages", max(sh.values())


def niveau_confiance(c):
    return "haute" if c >= 0.95 else "moyenne" if c >= 0.80 else "faible"


# ----------------------------------------------------------------------------
# 4. Analyse complète d'un PDF
# ----------------------------------------------------------------------------
COLONNES_ANALYSE = [
    "categorie", "raison_non_identifie", "confiance", "niveau_confiance",
    "pages", "pages_natives", "pages_scan_image", "pages_scan_ocr", "pages_image_partielle", "pages_illisibles",
    "pages_vectorielles", "pages_peu_texte", "pages_vides", "pages_erreur",
    "pages_scan_liste", "pages_sans_texte_liste", "chars_total", "nb_images", "nb_polices",
    "pdf_repare", "nb_avertissements_mupdf", "premier_avertissement",
    "meta_titre", "meta_auteur", "meta_producteur", "meta_date_creation", "producteur_evoque_scan",
    "champs_verifiables", "titre_detecte", "titre_methode", "auteurs_detectes", "encadrants_detectes",
    "annee_detectee", "resume_page", "abstract_page", "mots_cles_page", "sommaire_page", "nb_champs_sur_5",
    "commentaire",
]


def resultat_vide():
    return {c: "" for c in COLONNES_ANALYSE}


def non_identifie(res, raison):
    res["categorie"] = "non_identifie"
    res["raison_non_identifie"] = raison
    res["confiance"] = 0
    res["niveau_confiance"] = "faible"
    res["champs_verifiables"] = "non"
    return res


def titre_par_taille(page):
    try:
        d = page.get_text("dict")
    except Exception:
        return ""
    spans = []
    for b in d.get("blocks", []):
        for l in b.get("lines", []):
            for s in l.get("spans", []):
                t = s.get("text", "").strip()
                if len(t) >= 3:
                    spans.append((s["size"], t, s["bbox"][1]))
    if not spans:
        return ""
    mx = max(s[0] for s in spans)
    haut = sorted((s for s in spans if s[0] >= mx - 0.5), key=lambda s: s[2])
    return " ".join(t for _, t, _ in haut)[:150]


def analyser_pdf(chemin, pages_couv=PAGES_COUVERTURE):
    res = resultat_vide()
    try:
        taille = os.path.getsize(chemin)
    except OSError as e:
        return non_identifie(res, f"fichier inaccessible : {e}")
    if taille == 0:
        return non_identifie(res, "fichier vide (0 octet) - probablement non téléchargé ou corrompu")

    pymupdf.TOOLS.reset_mupdf_warnings()
    try:
        doc = pymupdf.open(chemin)
    except Exception as e:
        return non_identifie(res, f"ouverture impossible : {str(e)[:120]}")

    try:
        if doc.needs_pass and not doc.authenticate(""):
            return non_identifie(res, "PDF protégé par mot de passe")
        n = len(doc)
        res["pages"] = n
        if n == 0:
            return non_identifie(res, "PDF sans aucune page")
        res["pdf_repare"] = "oui" if doc.is_repaired else "non"

        meta = doc.metadata or {}
        res["meta_titre"] = (meta.get("title") or "")[:100]
        res["meta_auteur"] = (meta.get("author") or "")[:100]
        prod = " / ".join(x for x in ((meta.get("producer") or ""), (meta.get("creator") or "")) if x)
        res["meta_producteur"] = prod[:100]
        res["meta_date_creation"] = (meta.get("creationDate") or "")[:25]
        producteur_scan = bool(RE_PROD_SCAN.search(prod))
        res["producteur_evoque_scan"] = "oui" if producteur_scan else "non"

        cnt = Counter()
        pages_par_classe = defaultdict(list)
        chars_total = nb_images = 0
        polices = set()
        texte_couv = ""
        titre_taille = ""
        p_resume = p_abstract = p_mots = p_sommaire = ""

        for i, page in enumerate(doc):
            try:
                classe, n_car, texte, n_img = analyser_page(page, producteur_scan)
            except Exception:
                classe, n_car, texte, n_img = "erreur", 0, "", 0
            cnt[classe] += 1
            pages_par_classe[classe].append(i + 1)
            chars_total += n_car
            nb_images += n_img
            try:
                polices.update(f[3] for f in page.get_fonts())
            except Exception:
                pass

            lisible = classe in ("natif", "scan_ocr")
            if lisible:
                if i < pages_couv:
                    texte_couv += texte + "\n"
                    if i == 0 and classe == "natif":      # titre par la police : page 1 uniquement
                        titre_taille = titre_par_taille(page)
                # Résumé / mots-clés / sommaire : sur TOUTES les pages
                if not p_resume and RE_RESUME.search(texte):
                    p_resume = i + 1
                if not p_abstract and RE_ABSTRACT.search(texte):
                    p_abstract = i + 1
                if not p_mots and RE_MOTS_CLES.search(texte):
                    p_mots = i + 1
                if not p_sommaire and RE_SOMMAIRE.search(texte):
                    p_sommaire = i + 1

        res.update({
            "pages_natives": cnt["natif"], "pages_scan_image": cnt["scan"], "pages_scan_ocr": cnt["scan_ocr"],
            "pages_image_partielle": cnt["image_partielle"],
            "pages_illisibles": cnt["illisible"], "pages_vectorielles": cnt["vectoriel"],
            "pages_peu_texte": cnt["peu_de_texte"], "pages_vides": cnt["vide"], "pages_erreur": cnt["erreur"],
            "pages_scan_liste": plages(pages_par_classe["scan"] + pages_par_classe["scan_ocr"]
                                       + pages_par_classe["image_partielle"]),
            "pages_sans_texte_liste": plages(
                pages_par_classe["scan"] + pages_par_classe["vide"] + pages_par_classe["peu_de_texte"]
                + pages_par_classe["vectoriel"] + pages_par_classe["image_partielle"]),
            "chars_total": chars_total, "nb_images": nb_images, "nb_polices": len(polices),
        })

        categorie, raison, conf = decider(cnt, n, len(polices))
        res["categorie"] = categorie
        res["raison_non_identifie"] = raison if categorie == "non_identifie" else ""
        res["commentaire"] = raison if categorie != "non_identifie" else ""
        if categorie == "non_identifie":
            conf = 0.0
        elif res["pdf_repare"] == "oui":
            conf = min(conf, 0.90)
            res["commentaire"] = (res["commentaire"] + " | " if res["commentaire"] else "") + \
                "PDF réparé par MuPDF : vérifier que toutes les pages sont présentes"
        res["confiance"] = round(conf, 2)
        res["niveau_confiance"] = niveau_confiance(conf)

        # --- Champs ---
        res["champs_verifiables"] = "oui" if texte_couv.strip() else "non"
        if texte_couv.strip():
            titre = titre_apres_etiquette(texte_couv)
            if titre and not TITRES_INTERDITS.match(titre):
                res["titre_detecte"], res["titre_methode"] = titre, "etiquette"
            elif titre_taille and not TITRES_INTERDITS.match(titre_taille):
                res["titre_detecte"], res["titre_methode"] = titre_taille, "plus_grande_police"
            res["auteurs_detectes"] = cherche_nom("\n" + texte_couv, RE_AUTEUR)
            res["encadrants_detectes"] = cherche_nom(texte_couv, RE_ENCADRANT)
            m = RE_ANNEE_ACAD.search(texte_couv)
            if m:
                res["annee_detectee"] = re.sub(r"\s+", "", m.group(1))
            else:
                annees = RE_ANNEE.findall(texte_couv)
                if annees:
                    res["annee_detectee"] = Counter(annees).most_common(1)[0][0]
        res["resume_page"], res["abstract_page"] = p_resume, p_abstract
        res["mots_cles_page"], res["sommaire_page"] = p_mots, p_sommaire
        res["nb_champs_sur_5"] = sum(bool(res[c]) for c in (
            "titre_detecte", "auteurs_detectes", "encadrants_detectes", "annee_detectee")) + int(bool(p_resume or p_abstract))
    except Exception as e:
        return non_identifie(res, f"erreur d'analyse : {str(e)[:120]}")
    finally:
        try:
            doc.close()
        except Exception:
            pass

    avert = [l for l in (pymupdf.TOOLS.mupdf_warnings() or "").split("\n") if l.strip()]
    res["nb_avertissements_mupdf"] = len(avert)
    res["premier_avertissement"] = avert[0][:100] if avert else ""
    return res


def vignette(chemin, sortie):
    try:
        with pymupdf.open(chemin) as d:
            if len(d):
                d[0].get_pixmap(matrix=pymupdf.Matrix(0.4, 0.4)).save(str(sortie))
    except Exception:
        pass


# ----------------------------------------------------------------------------
# 5. Programme principal
# ----------------------------------------------------------------------------
def main():
    global MIN_CHARS
    ap = argparse.ArgumentParser(description="Typologie texte natif v2")
    ap.add_argument("--src", required=True, help="dossier racine du corpus (ex: DONNEES)")
    ap.add_argument("--out", required=True, help="dossier des résultats")
    ap.add_argument("--combine-dir", help="dossier où copier tous les PDF (défaut: <out>/corpus_combine)")
    ap.add_argument("--no-combine", action="store_true", help="ne pas copier les PDF")
    ap.add_argument("--avec-images", action="store_true", help="copier aussi les images")
    ap.add_argument("--vignettes", action="store_true", help="vignette de la page 1 des non_identifie")
    ap.add_argument("--pages-couverture", type=int, default=PAGES_COUVERTURE)
    ap.add_argument("--min-chars", type=int, default=MIN_CHARS)
    args = ap.parse_args()
    MIN_CHARS = args.min_chars

    t0 = time.time()
    racine, sortie = Path(args.src).resolve(), Path(args.out).resolve()
    sortie.mkdir(parents=True, exist_ok=True)
    dossier_combine = Path(args.combine_dir).resolve() if args.combine_dir else sortie / "corpus_combine"
    erreurs = []

    # 1. ZIP
    print("== 1/6 Extraction des ZIP ==")
    extraire_tous_les_zip(racine, erreurs)

    # 2. Liste des fichiers
    print("\n== 2/6 Inventaire ==")
    exclus = {sortie, dossier_combine}
    fichiers = []
    for dp, dns, fns in os.walk(racine):
        dns[:] = [d for d in dns if d.lower() not in IGNORER_DOSSIERS and Path(dp, d).resolve() not in exclus]
        for fn in fns:
            if fn.lower() in IGNORER_NOMS or fn.lower().endswith(".zip"):
                continue
            fichiers.append(Path(dp, fn))
    fichiers.sort(key=lambda p: str(p).lower())
    print(f"{len(fichiers)} fichiers (hors ZIP)")

    # 3. Empreintes et doublons
    print("\n== 3/6 Empreintes (détection des doublons) ==")
    infos = {}
    groupes = defaultdict(list)
    for k, f in enumerate(fichiers, 1):
        try:
            taille = f.stat().st_size
            cle = sha256(f) if taille > 0 else f"vide::{f}"
        except OSError as e:
            taille, cle = -1, f"illisible::{f}"
            erreurs.append((str(f), f"lecture impossible : {e}"))
        infos[f] = (taille, cle)
        groupes[cle].append(f)
        if k % 100 == 0:
            print(f"  {k}/{len(fichiers)}")

    def priorite(p):
        s = str(p)
        return ("_extrait" in s, len(s), s.lower())

    reference = {cle: sorted(lst, key=priorite)[0] for cle, lst in groupes.items()}

    # 4. Combinaison dans un seul dossier
    pdf_uniques = sorted((ref for ref in reference.values() if ref.suffix.lower() == ".pdf"), key=priorite)
    identifiant = {ref: f"{i:04d}" for i, ref in enumerate(sorted(pdf_uniques, key=lambda p: str(p).lower()), 1)}
    nom_combine = {}
    if not args.no_combine:
        print(f"\n== 4/6 Combinaison des {len(pdf_uniques)} PDF uniques -> {dossier_combine} ==")
        total = sum(max(infos[p][0], 0) for p in pdf_uniques)
        dossier_combine.mkdir(parents=True, exist_ok=True)
        libre = shutil.disk_usage(dossier_combine).free
        if libre < total * 1.1:
            print(f"  ATTENTION : espace libre insuffisant ({libre / 1e9:.1f} Go pour {total / 1e9:.1f} Go). "
                  f"Copie ignorée : utilisez --combine-dir vers un autre disque.")
        else:
            for p in pdf_uniques:
                nom = f"{identifiant[p]}__{nom_sur(p.stem)}.pdf"
                try:
                    shutil.copy2(lp(p), lp(dossier_combine / nom))
                    nom_combine[p] = nom
                except Exception as e:
                    erreurs.append((str(p), f"copie impossible : {e}"))
            if args.avec_images:
                (dossier_combine / "images").mkdir(exist_ok=True)
                for cle, ref in reference.items():
                    if ref.suffix.lower() in IMAGE_EXT:
                        try:
                            shutil.copy2(lp(ref), lp(dossier_combine / "images" / f"{nom_sur(str(ref.relative_to(racine)).replace(os.sep, '__'), 120)}"))
                        except Exception as e:
                            erreurs.append((str(ref), f"copie image impossible : {e}"))
            print(f"  {len(nom_combine)} PDF copiés")
    else:
        print("\n== 4/6 Combinaison ignorée (--no-combine) ==")

    # 5. Analyse
    print(f"\n== 5/6 Analyse de {len(pdf_uniques)} PDF uniques (toutes les pages) ==")
    analyses = {}
    t_a = time.time()
    for k, p in enumerate(pdf_uniques, 1):
        res = analyser_pdf(str(p), args.pages_couverture)
        analyses[infos[p][1]] = res
        ecoule = time.time() - t_a
        reste = ecoule / k * (len(pdf_uniques) - k)
        print(f"  [{k}/{len(pdf_uniques)}] {res['categorie']:<18} {p.name[:60]}  (reste ~{reste / 60:.0f} min)", flush=True)

    # 6. Écriture des résultats
    print("\n== 6/6 Écriture des résultats ==")
    colonnes = ["id", "fichier", "nom_combine", "dossier_source", "extension", "taille_Mo", "sha256_court",
                "statut_doublon", "doublon_de"] + COLONNES_ANALYSE
    lignes = []
    for f in fichiers:
        taille, cle = infos[f]
        ref = reference[cle]
        rel = str(f.relative_to(racine))
        ext = f.suffix.lower()
        ligne = {c: "" for c in colonnes}
        ligne.update({
            "fichier": rel, "extension": ext, "taille_Mo": round(max(taille, 0) / 1e6, 2),
            "dossier_source": rel.split(os.sep)[0] if os.sep in rel else "(racine)",
            "sha256_court": cle[:12] if not cle.startswith(("vide::", "illisible::")) else "",
            "statut_doublon": "unique" if f == ref else "doublon",
            "doublon_de": "" if f == ref else str(ref.relative_to(racine)),
        })
        if ext == ".pdf":
            ligne["id"] = identifiant[ref]
            ligne["nom_combine"] = nom_combine.get(ref, "")
            ligne.update(analyses[cle])
        elif ext in IMAGE_EXT:
            ligne["categorie"] = "image_hors_pdf"
            ligne["commentaire"] = "image : pas de texte natif possible"
        else:
            ligne["categorie"] = "autre_format"
        lignes.append(ligne)

    def ecrire(nom, cols, rows):
        with open(sortie / nom, "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=cols, delimiter=";", extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)

    ecrire("typologie_v2.csv", colonnes, lignes)
    pdf_lignes = [l for l in lignes if l["extension"] == ".pdf"]
    pdf_uniq_l = [l for l in pdf_lignes if l["statut_doublon"] == "unique"]
    ecrire("non_identifies.csv",
           ["id", "fichier", "nom_combine", "raison_non_identifie", "pages", "taille_Mo", "pdf_repare",
            "nb_avertissements_mupdf", "premier_avertissement"],
           [l for l in pdf_uniq_l if l["categorie"] == "non_identifie"])
    ecrire("doublons.csv", ["sha256_court", "fichier", "doublon_de"],
           [l for l in lignes if l["statut_doublon"] == "doublon" and l["sha256_court"]])
    ecrire("manifeste_combine.csv", ["id", "nom_combine", "fichier", "taille_Mo", "sha256_court"],
           [l for l in pdf_uniq_l])

    # Échantillon pour contrôler les champs à la main (30 PDF tirés au hasard, graine fixe)
    candidats = [l for l in pdf_uniq_l if l["champs_verifiables"] == "oui"]
    echantillon = random.Random(42).sample(candidats, min(30, len(candidats)))
    for l in echantillon:
        for c in ("titre_correct", "auteurs_corrects", "encadrants_corrects", "annee_correcte", "resume_present_reel"):
            l[c] = ""
    ecrire("echantillon_controle.csv",
           ["id", "fichier", "titre_detecte", "titre_correct", "auteurs_detectes", "auteurs_corrects",
            "encadrants_detectes", "encadrants_corrects", "annee_detectee", "annee_correcte",
            "resume_page", "abstract_page", "resume_present_reel"], echantillon)

    # Dossier a_verifier
    a_verifier = [l for l in pdf_uniq_l if l["categorie"] == "non_identifie"]
    if a_verifier:
        dv = sortie / "a_verifier"
        dv.mkdir(exist_ok=True)
        for l in a_verifier:
            src = racine / l["fichier"]
            nom = f"{l['id']}__{nom_sur(Path(l['fichier']).stem)}.pdf"
            try:
                if os.path.getsize(src) > 0:
                    shutil.copy2(lp(src), lp(dv / nom))
                    if args.vignettes:
                        (dv / "vignettes").mkdir(exist_ok=True)
                        vignette(str(src), dv / "vignettes" / (Path(nom).stem + ".png"))
            except Exception as e:
                erreurs.append((str(src), f"copie a_verifier impossible : {e}"))

    # Résumé
    L = []
    cats = ["natif", "mixte_natif_scan", "scan_avec_ocr", "scan_pur", "non_identifie"]
    L.append(f"Durée : {(time.time() - t0) / 60:.1f} min")
    L.append(f"Fichiers analysés (hors ZIP) : {len(lignes)}")
    L.append(f"  PDF : {len(pdf_lignes)} fichiers, dont {len(pdf_uniq_l)} uniques "
             f"({len(pdf_lignes) - len(pdf_uniq_l)} doublons exacts)")
    L.append(f"  Images : {sum(1 for l in lignes if l['categorie'] == 'image_hors_pdf')}")
    ext_autres = Counter(l["extension"] for l in lignes if l["categorie"] == "autre_format")
    L.append(f"  Autres formats : {sum(ext_autres.values())} {dict(ext_autres)}")
    L.append("")
    L.append("TYPOLOGIE DES PDF (PDF uniques, doublons exclus)")
    c_u = Counter(l["categorie"] for l in pdf_uniq_l)
    c_f = Counter(l["categorie"] for l in pdf_lignes)
    L.append(f"  {'categorie':<20}{'uniques':>8}{'%':>8}{'avec doublons':>16}")
    for c in cats:
        L.append(f"  {c:<20}{c_u[c]:>8}{c_u[c] / max(len(pdf_uniq_l), 1):>8.1%}{c_f[c]:>16}")
    L.append("")
    if a_verifier:
        L.append("RAISONS des non_identifie (PDF uniques) :")
        for r, n in Counter(l["raison_non_identifie"].split(" : ")[0] for l in a_verifier).most_common():
            L.append(f"  {n:>4}  {r}")
        L.append("  -> liste : non_identifies.csv ; copies dans a_verifier\\")
        L.append("")
    conf = Counter(l["niveau_confiance"] for l in pdf_uniq_l if l["categorie"] != "non_identifie")
    L.append(f"Confiance du classement (hors non_identifie) : {dict(conf)}")
    reps = sum(1 for l in pdf_uniq_l if l["pdf_repare"] == "oui")
    avs = sum(1 for l in pdf_uniq_l if str(l["nb_avertissements_mupdf"]) not in ("", "0"))
    L.append(f"PDF réparés par MuPDF : {reps} ; PDF avec avertissements : {avs}")
    L.append("")
    verif = [l for l in pdf_uniq_l if l["champs_verifiables"] == "oui"]
    L.append(f"CHAMPS (PDF uniques dont la couverture contient du texte lisible : {len(verif)})")
    for nom, col in (("titre", "titre_detecte"), ("auteurs", "auteurs_detectes"),
                     ("encadrants", "encadrants_detectes"), ("année", "annee_detectee")):
        L.append(f"  {nom:<12}{sum(1 for l in verif if l[col]):>5}/{len(verif)}")
    L.append(f"  {'résumé':<12}{sum(1 for l in verif if l['resume_page'] or l['abstract_page']):>5}/{len(verif)}"
             f"   (cherché sur toutes les pages)")
    L.append(f"  {'mots-clés':<12}{sum(1 for l in verif if l['mots_cles_page']):>5}/{len(verif)}")
    L.append(f"  {'sommaire':<12}{sum(1 for l in verif if l['sommaire_page']):>5}/{len(verif)}")
    meth = Counter(l["titre_methode"] for l in verif if l["titre_detecte"])
    L.append(f"  (titre : méthode {dict(meth)})")
    L.append(f"  Les {len(pdf_uniq_l) - len(verif)} autres PDF n'ont pas de texte lisible en couverture : champs non vérifiables.")
    L.append("  Ces champs sont des détections automatiques : à valider avec echantillon_controle.csv")
    L.append("")
    L.append("PRODUCTEUR DU PDF x CATÉGORIE (PDF uniques ; 25 premiers caractères)")
    prod = defaultdict(Counter)
    for l in pdf_uniq_l:
        nom_p = (l["meta_producteur"] or "(vide)")[:25]
        prod[nom_p][l["categorie"]] += 1
    L.append(f"  {'producteur':<27}" + "".join(f"{c[:9]:>11}" for c in cats))
    for nom_p, cc in sorted(prod.items(), key=lambda kv: -sum(kv[1].values()))[:12]:
        L.append(f"  {nom_p:<27}" + "".join(f"{cc[c]:>11}" for c in cats))
    L.append("")
    L.append("PAR DOSSIER SOURCE (tous les fichiers PDF, doublons inclus)")
    tab = defaultdict(Counter)
    for l in pdf_lignes:
        tab[l["dossier_source"]][l["categorie"]] += 1
    L.append(f"  {'dossier':<38}" + "".join(f"{c[:9]:>11}" for c in cats))
    for d in sorted(tab):
        L.append(f"  {d[:37]:<38}" + "".join(f"{tab[d][c]:>11}" for c in cats))
    if erreurs:
        L.append("")
        L.append("ERREURS :")
        L += [f"  {a} -> {b}" for a, b in erreurs]
    texte = "\n".join(L)
    (sortie / "resume.txt").write_text(texte, encoding="utf-8")
    print("\n" + texte)
    print(f"\nRésultats dans : {sortie}")


if __name__ == "__main__":
    main()