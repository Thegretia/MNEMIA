r"""
controle_natifs.py - Tâche J2 : vérifier les transcriptions natives et repérer
les pertes de texte utiles au GRU. Produit l'échantillon texte contrôlé.

Entrée : DEPOT_MNEMIA\01_PDF_natifs\*.pdf (PDF natifs sans doublons)
Sortie (dans DEPOT_MNEMIA\controle_texte\, JAMAIS sur GitHub : vrais mémoires) :
  mesures_natifs.csv            une ligne par PDF : indicateurs de perte (aucun texte copié)
  echantillon_a_controler.csv   30 PDF tirés au hasard, colonnes vides à remplir à la main
  resume_natifs.txt             chiffres agrégés (seuls ces chiffres iront dans le rapport)

Usage : python scripts\controle_natifs.py ..\DEPOT_MNEMIA
"""
import csv
import random
import re
import sys
import unicodedata
from pathlib import Path

import pymupdf

PAGES = 3  # on contrôle les 3 premières pages (couverture, remerciements, résumé éventuel)

# Indices que le GRU utilise (cahier des charges : "soutenu", année à 4 chiffres,
# "Directeur de mémoire"). Comparés sur du texte sans accents ni majuscules.
INDICES = {
    "soutenu": r"soutenu|soutenance|defended|defense",
    "directeur": r"directeur|encadr|supervis|sous la direction",
    "annee": r"\b(19|20)\d{2}\b",
    "memoire": r"memoire|thesis|these|rapport",
    "diplome": r"ingenieur|master|licence|diplome",
}


def sans_accents(t):
    return "".join(c for c in unicodedata.normalize("NFD", t.lower())
                   if not unicodedata.combining(c))


def nettoyer(t):
    """Même nettoyage conservateur que pour le GRU."""
    t = unicodedata.normalize("NFKC", t).replace("\u00ad", "")
    t = re.sub(r"(?<=\w)-\n(?=[a-zà-ÿ])", "", t)
    return " ".join(t.split())


def analyser(chemin):
    """Retourne un dictionnaire d'indicateurs pour un PDF (aucun texte n'est conservé)."""
    r = {"doc_id": chemin.stem, "pages": 0, "erreur": "", "alertes": ""}
    try:
        doc = pymupdf.open(chemin)
    except Exception as e:  # PDF cassé : on le signale, on continue
        r["erreur"] = str(e)[:80]
        r["alertes"] = "texte_quasi_absent"
        return r
    with doc:
        r["pages"] = len(doc)
        brut, vides, p1_image = "", 0, "non"
        for i in range(min(PAGES, len(doc))):
            page = doc[i]
            t = page.get_text()
            brut += "\n" + t
            if len(t.strip()) < 20:
                vides += 1
            if i == 0:  # une image couvre-t-elle l'essentiel de la page 1 ?
                aire = page.rect.width * page.rect.height
                for img in page.get_image_info():
                    b = pymupdf.Rect(img["bbox"])
                    if b.width * b.height > 0.6 * aire:
                        p1_image = "oui"
    propre = nettoyer(brut)
    lettres = sum(c.isalpha() for c in propre)
    r["pages_controlees"] = min(PAGES, r["pages"])
    r["pages_sans_texte"] = vides
    r["p1_grande_image"] = p1_image
    r["caracteres"] = len(propre)
    # Signes d'une police mal décodée (texte copiable mais faux)
    r["car_remplacement"] = brut.count("\ufffd")
    r["car_prive"] = sum(0xE000 <= ord(c) <= 0xF8FF for c in brut)
    r["motifs_cid"] = len(re.findall(r"\(cid:\d+\)", brut))
    # Ce que le nettoyage corrige : à appliquer avant le GRU
    r["ligatures"] = sum(0xFB00 <= ord(c) <= 0xFB06 for c in brut)
    r["cesures"] = len(re.findall(r"(?<=\w)-\n(?=[a-zà-ÿ])", brut))
    r["part_lettres"] = round(lettres / max(len(propre), 1), 2)
    norm = sans_accents(propre)
    for nom, motif in INDICES.items():
        r["indice_" + nom] = "oui" if re.search(motif, norm) else "non"
    alertes = []
    if r["caracteres"] < 50:
        alertes.append("texte_quasi_absent")
    if r["car_remplacement"] or r["car_prive"] or r["motifs_cid"]:
        alertes.append("police_mal_decodee")
    if p1_image == "oui":
        alertes.append("couverture_en_image")
    if r["indice_annee"] == "non" or r["indice_memoire"] == "non":
        alertes.append("indices_manquants")
    r["alertes"] = ";".join(alertes)
    return r


def main(depot):
    depot = Path(depot)
    sortie = depot / "controle_texte"
    sortie.mkdir(exist_ok=True)
    mesures = [analyser(p) for p in sorted((depot / "01_PDF_natifs").glob("*.pdf"))]
    if not mesures:
        sys.exit("Aucun PDF dans 01_PDF_natifs")
    colonnes = list(max(mesures, key=len).keys())
    with open(sortie / "mesures_natifs.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=colonnes, delimiter=";", restval="")
        w.writeheader()
        w.writerows(mesures)

    # Échantillon à contrôler à la main : graine fixe donc reproductible.
    # Jusqu'à 10 PDF avec alerte (pour voir de vraies pertes), le reste sans alerte.
    avec = [m for m in mesures if m["alertes"]]
    sans = [m for m in mesures if not m["alertes"]]
    rnd = random.Random(42)
    choix = rnd.sample(avec, min(10, len(avec)))
    choix += rnd.sample(sans, min(30 - len(choix), len(sans)))
    with open(sortie / "echantillon_a_controler.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["doc_id", "alertes", "perte_constatee (oui/non)",
                    "ou (couverture/resume/autre)", "mots_perdus_utiles_GRU", "commentaire"])
        for m in choix:
            w.writerow([m["doc_id"], m["alertes"], "", "", "", ""])

    n = len(mesures)
    lignes = [f"PDF natifs analyses : {n} (3 premieres pages)"]
    for cle in ("texte_quasi_absent", "police_mal_decodee", "couverture_en_image", "indices_manquants"):
        k = sum(1 for m in mesures if cle in m["alertes"])
        lignes.append(f"  {cle:<22}{k:>4}  ({100 * k / n:.1f} %)")
    lignes.append(f"  avec ligatures a nettoyer : {sum(1 for m in mesures if m.get('ligatures'))}")
    lignes.append(f"  avec cesures a recoller   : {sum(1 for m in mesures if m.get('cesures'))}")
    lignes.append(f"Echantillon a controler a la main : {len(choix)} PDF "
                  f"(dont {min(10, len(avec))} avec alerte)")
    lignes.append("Indicateurs automatiques : une perte n'est confirmee qu'apres controle visuel.")
    (sortie / "resume_natifs.txt").write_text("\n".join(lignes), encoding="utf-8")
    print("\n".join(lignes))
    print("\nFichiers dans :", sortie.resolve())


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])