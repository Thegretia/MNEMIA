r"""
tester_crops_natifs.py - Jour 3 : tester les crops issus des zones detectees
sur des champs natifs SYNTHETIQUES (aucun vrai memoire).

Principe :
  1. On fabrique des pages de garde PDF avec 4 zones : THEME, AUTEURS, ENCADRANTS, ANNEE.
     On connait donc le texte attendu et l'emplacement exact de chaque zone.
  2. On simule ce que ferait le detecteur : boites parfaites, decalees, trop serrees,
     trop larges ou absentes.
  3. Pour chaque boite on decoupe (crop) la page, on lit le texte natif du crop
     et on le compare au texte attendu.
  4. On ecrit les crops en images (jeu de crops) et un rapport.

Les boites sont en coordonnees NORMALISEES (0 a 1, par rapport a la page) : x0, y0, x1, y1.
Si le detecteur de l'equipe donne des pixels, il suffit de diviser par largeur/hauteur.

Usage : python scripts\tester_crops_natifs.py
Sortie : crops_natifs\  (images + rapport_crops.md + resultats_crops.json)
"""
import json
import unicodedata
from collections import Counter
from pathlib import Path

import pymupdf

SORTIE = Path("crops_natifs")
LARGEUR, HAUTEUR = 595, 842  # page A4 en points

# Zones de la page de garde (normalisees) : label -> boite exacte
ZONES = {
    "THEME": (0.10, 0.18, 0.90, 0.30),
    "AUTEURS": (0.10, 0.40, 0.90, 0.46),
    "ENCADRANTS": (0.10, 0.52, 0.90, 0.58),
    "ANNEE": (0.35, 0.92, 0.65, 0.96),
}

# Textes inventes : aucune personne reelle
DOCUMENTS = [
    {"id": "SYN-CROP-0001", "THEME": "Detection des anomalies d'un reseau electrique", "AUTEURS": "ETUDIANT Fictif Alpha",
     "ENCADRANTS": "Pr. ENSEIGNANT Fictif Beta", "ANNEE": "2025-2026"},
    {"id": "SYN-CROP-0002", "THEME": "Conception d'un systeme efficace de classification des defauts", "AUTEURS": "ETUDIANT Fictif Gamma ; ETUDIANT Fictif Delta",
     "ENCADRANTS": "Dr. ENSEIGNANT Fictif Epsilon", "ANNEE": "2024-2025"},
    {"id": "SYN-CROP-0003", "THEME": "Archivage intelligent de documents", "AUTEURS": "ETUDIANT Fictif Zeta",
     "ENCADRANTS": "", "ANNEE": "2025"},  # encadrant absent : champ vide attendu
]

# Ce que le detecteur est cense avoir produit : (nom du cas, fonction qui deforme la boite)
CAS_DETECTEUR = {
    "parfait": lambda b: b,
    "decale_leger": lambda b: (b[0] + 0.01, b[1] + 0.004, b[2] + 0.01, b[3] + 0.004),
    "trop_serre": lambda b: (b[0] + 0.30, b[1], b[2] - 0.30, b[3]),   # coupe le texte
    "trop_large": lambda b: (b[0], b[1] - 0.09, b[2], b[3] + 0.09),   # deborde sur les zones voisines
}


def ecrire(page, boite, texte, taille):
    """Ecrit un texte dans une zone de la page, en texte natif."""
    if not texte:
        return
    r = pymupdf.Rect(boite[0] * LARGEUR, boite[1] * HAUTEUR, boite[2] * LARGEUR, boite[3] * HAUTEUR)
    page.insert_htmlbox(r, f'<p style="font-size:{taille}px;margin:0">{texte}</p>')


def fabriquer_pdf(doc_info, chemin):
    doc = pymupdf.open()
    page = doc.new_page(width=LARGEUR, height=HAUTEUR)
    for label, boite in ZONES.items():
        ecrire(page, boite, doc_info[label], 16 if label == "THEME" else 12)
    doc.save(chemin)


def norm(t):
    """Compare sans accents, casse ni retours a la ligne."""
    t = unicodedata.normalize("NFKC", t).lower().replace("\u00ad", "")
    t = "".join(c for c in unicodedata.normalize("NFD", t) if not unicodedata.combining(c))
    return " ".join(t.split())


def verdict(attendu, lu):
    """Classe le resultat d'un crop."""
    a, l = norm(attendu), norm(lu)
    if a == "" and l == "":
        return "ok_champ_absent"
    if l == a:
        return "ok"
    if l == "":
        return "vide"
    if a == "":
        return "bruit_sur_champ_absent"
    if a in l:
        return "trop_large"      # le crop contient le champ + du texte voisin
    if l in a:
        return "tronque"         # le crop ne contient qu'une partie du champ
    return "faux"


def main():
    (SORTIE / "pdf").mkdir(parents=True, exist_ok=True)
    (SORTIE / "images").mkdir(exist_ok=True)
    resultats = []
    for info in DOCUMENTS:
        chemin = SORTIE / "pdf" / f"{info['id']}.pdf"
        fabriquer_pdf(info, chemin)
        with pymupdf.open(chemin) as doc:
            page = doc[0]
            for cas, deforme in CAS_DETECTEUR.items():
                for label, boite in ZONES.items():
                    b = deforme(boite)
                    clip = pymupdf.Rect(b[0] * LARGEUR, b[1] * HAUTEUR, b[2] * LARGEUR, b[3] * HAUTEUR)
                    # Boite vide ou inversee (largeur/hauteur < 5 points) : impossible a decouper
                    if clip.width < 5 or clip.height < 5:
                        resultats.append({"doc": info["id"], "zone": label, "cas": cas,
                                          "verdict": "boite_invalide", "image": ""})
                        continue
                    lu = page.get_text("text", clip=clip)
                    # On enregistre le crop pour pouvoir le regarder
                    nom_img = f"{info['id']}_{label}_{cas}.png"
                    page.get_pixmap(clip=clip, dpi=100).save(SORTIE / "images" / nom_img)
                    resultats.append({"doc": info["id"], "zone": label, "cas": cas,
                                      "verdict": verdict(info[label], lu), "image": nom_img})
            # Cas particulier : zone non detectee (aucune boite) -> la sortie doit etre vide
            for label in ZONES:
                v = "ok_champ_absent" if info[label] == "" else "zone_non_detectee"
                resultats.append({"doc": info["id"], "zone": label, "cas": "non_detectee",
                                  "verdict": v, "image": ""})

    (SORTIE / "resultats_crops.json").write_text(json.dumps(resultats, ensure_ascii=False, indent=1), encoding="utf-8")

    # Rapport : tableau cas x verdict
    lignes = ["# Test des crops sur champs natifs synthetiques", "",
              "| cas du detecteur | ok | tronque | trop_large | vide | faux | zone_non_detectee | boite_invalide |",
              "|---|---|---|---|---|---|---|---|"]
    for cas in list(CAS_DETECTEUR) + ["non_detectee"]:
        c = Counter(r["verdict"].replace("ok_champ_absent", "ok") for r in resultats if r["cas"] == cas)
        lignes.append(f"| {cas} | " + " | ".join(str(c[k]) for k in
                      ("ok", "tronque", "trop_large", "vide", "faux", "zone_non_detectee", "boite_invalide")) + " |")
    lignes += ["", "Lecture : 'ok' = texte du crop identique au champ attendu.",
               "Limite : PDF fabriques par script ; les boites sont simulees, pas celles du vrai detecteur."]
    (SORTIE / "rapport_crops.md").write_text("\n".join(lignes), encoding="utf-8")
    print("\n".join(lignes))


if __name__ == "__main__":
    main()