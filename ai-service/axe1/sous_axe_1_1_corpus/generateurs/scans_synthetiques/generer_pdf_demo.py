"""Génère de petits PDF numériques 100 % synthétiques (niveau N0) pour tester la simulation de scans.

Ce n'est pas le générateur officiel du corpus 1.1 : il sert à produire un lot de démonstration
tant que les PDF synthétiques de l'équipe ne sont pas disponibles. Chaque page porte la mention
« DOCUMENT SYNTHÉTIQUE » et les noms sont tirés au hasard dans des listes fictives.

    python sous_axe_1_1_corpus/generateurs/scans_synthetiques/generer_pdf_demo.py --out data/synthetique/pdf --n 12
Produit : <out>/<doc_id>.pdf et <out>/../annotations_sources.json (boîtes [x,y,w,h] à 200 dpi).
Identifiants : MNM-400001 et suivants (plage réservée aux démonstrations, voir commun/corpus.py).
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

import pymupdf as fitz  # PyMuPDF (AGPL-3.0)

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from commun.corpus import PLAGE_DEMO, doc_id_de_numero

A4 = fitz.paper_rect("a4")  # 595 x 842 points
DPI = 200
K = DPI / 72.0  # points -> pixels à 200 dpi
MENTION = "DOCUMENT SYNTHÉTIQUE - N0 - AUCUNE DONNÉE RÉELLE"
NOMS = ["NGONO", "TCHOUA", "MBARGA", "FOTSO", "KAMGA", "ESSOMBA", "NJOYA", "ABENA", "NANA", "EKANE"]
PRENOMS = ["Jean", "Aline", "Paul", "Carine", "Yves", "Estelle", "Hervé", "Laure", "Serge", "Inès"]
MOTS = ["SYSTÈME", "D'ARCHIVAGE", "INTELLIGENT", "DÉTECTION", "DES", "ZONES", "RÉSEAUX", "NEURONES",
        "APPRENTISSAGE", "PROFOND", "POUR", "LA", "GESTION", "DOCUMENTS", "UNIVERSITAIRES", "ANALYSE"]


POLICES = {"reg": "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
           "gras": "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"}


def police(page, gras):
    """Police TrueType (accents corrects) ; repli sur Helvetica si DejaVu est absente."""
    cle = "gras" if gras else "reg"
    if Path(POLICES[cle]).exists():
        page.insert_font(fontname=cle, fontfile=POLICES[cle])
        return cle, fitz.Font(fontfile=POLICES[cle])
    nom = "hebo" if gras else "helv"
    return nom, fitz.Font(nom)


def ligne(page, texte, x_centre, y, taille, gras=False):
    """Écrit une ligne centrée ; renvoie le rectangle réel de l'encre (en points)."""
    nom, f = police(page, gras)
    lw = f.text_length(texte, fontsize=taille)
    x = x_centre - lw / 2
    page.insert_text((x, y), texte, fontname=nom, fontsize=taille)
    return rect_reel(page, texte, fitz.Rect(x - 2, y - taille, x + lw + 2, y + taille * 0.4))


def rect_reel(page, texte, zone):
    """Rectangle mesuré sur la page (search_for) ; à défaut, rectangle estimé."""
    hits = [r for r in page.search_for(texte, clip=zone)]
    return hits[0] if hits else zone


def bloc(page, lignes, x_centre, y, taille, gras=False):
    r = None
    for t in lignes:
        rr = ligne(page, t, x_centre, y, taille, gras)
        r = rr if r is None else r | rr
        y += taille * 1.35
    return r, y


def px(r: fitz.Rect):
    return [round(r.x0 * K), round(r.y0 * K), round(r.width * K), round(r.height * K)]


def page_de_garde(doc, rng):
    p = doc.new_page(width=A4.width, height=A4.height)
    cx = A4.width / 2 + rng.uniform(-15, 15)
    y = 60
    for t in ["RÉPUBLIQUE DU CAMEROUN (FICTIF)", "UNIVERSITÉ SYNTHÉTIQUE", "ÉCOLE D'INGÉNIEURS EXEMPLE"]:
        ligne(p, t, cx, y, 10)
        y += 15
    y += rng.uniform(70, 130)
    ligne(p, "THÈME :", cx, y, 12, True)
    y += 26
    mots = rng.sample(MOTS, rng.randint(5, 10))
    titre = [" ".join(mots[i:i + 3]) for i in range(0, len(mots), 3)]
    boites = []
    r, y = bloc(p, titre, cx, y, rng.uniform(15, 19), True)
    boites.append({"label": "titre", "bbox": px(r)})
    y += rng.uniform(40, 90)
    ligne(p, "Présenté par :", 170, y, 11)
    y += 20
    auteurs = [f"{rng.choice(NOMS)} {rng.choice(PRENOMS)}" for _ in range(rng.randint(1, 3))]
    r, y = bloc(p, auteurs, 170, y, 12)
    boites.append({"label": "auteurs", "bbox": px(r)})
    y += rng.uniform(25, 60)
    if rng.random() < 0.9:
        ligne(p, "Sous la direction de :", A4.width - 170, y, 11)
        y += 20
        enc = [f"{rng.choice(['Dr', 'Pr'])} {rng.choice(NOMS)} {rng.choice(PRENOMS)}" for _ in range(rng.randint(1, 2))]
        r, y = bloc(p, enc, A4.width - 170, y, 12)
        boites.append({"label": "encadrants", "bbox": px(r)})
    an = rng.randint(2012, 2025)
    yy = max(y + 40, A4.height - rng.uniform(90, 140))
    val = f"{an - 1}-{an}"
    # Guide d'annotation : la boîte « annee » n'englobe que les chiffres, pas le libellé.
    ligne(p, f"Année académique {val}", cx, yy, 12)
    r = rect_reel(p, val, fitz.Rect(0, yy - 14, A4.width, yy + 6))
    boites.append({"label": "annee", "bbox": px(r)})
    ligne(p, MENTION, A4.width / 2, A4.height - 20, 7)
    return boites


def page_texte(doc, rng):
    p = doc.new_page(width=A4.width, height=A4.height)
    y = 80
    ligne(p, rng.choice(["REMERCIEMENTS", "RÉSUMÉ", "INTRODUCTION GÉNÉRALE"]), A4.width / 2, y, 14, True)
    y += 40
    for _ in range(rng.randint(14, 24)):
        mots = " ".join(rng.choice(MOTS).lower() for _ in range(rng.randint(8, 12)))
        nom, _ = police(p, False)
        p.insert_text((70, y), mots.capitalize() + ".", fontname=nom, fontsize=11)
        y += 18
    ligne(p, MENTION, A4.width / 2, A4.height - 20, 7)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--n", type=int, default=12)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--premier", type=int, default=PLAGE_DEMO[0],
                    help="numéro du premier identifiant (plage MNM-400001 à MNM-499999 réservée aux démonstrations)")
    a = ap.parse_args()
    rng = random.Random(a.seed)
    a.out.mkdir(parents=True, exist_ok=True)
    ann = []
    for i in range(1, a.n + 1):
        n = a.premier + i - 1
        if not PLAGE_DEMO[0] <= n <= PLAGE_DEMO[1]:
            raise SystemExit(f"numéro {n} hors de la plage des démonstrations {PLAGE_DEMO}")
        doc_id = doc_id_de_numero(n)
        doc = fitz.open()
        boites = page_de_garde(doc, rng)
        for _ in range(rng.randint(1, 2)):
            page_texte(doc, rng)
        doc.set_metadata({"title": doc_id, "subject": "Corpus synthétique N0 (MNEMIA axe 1)",
                          "keywords": f"doc_id={doc_id};synthetique=1", "creator": "generer_pdf_demo.py"})
        doc.save(a.out / f"{doc_id}.pdf", garbage=3, deflate=True)
        ann.append({"doc_id": doc_id, "largeur": round(A4.width * K), "hauteur": round(A4.height * K), "boites": boites})
    with open(a.out.parent / "annotations_sources.json", "w", encoding="utf-8") as f:
        json.dump(ann, f, ensure_ascii=False, indent=2)
    print(f"{a.n} PDF synthétiques dans {a.out}")


if __name__ == "__main__":
    main()
