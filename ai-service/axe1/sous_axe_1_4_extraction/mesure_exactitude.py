"""
mesure_exactitude.py - Exactitude des champs extraits (cible O3 : >= 55 %).

Entrée : echantillon_controle.csv, dont les colonnes de référence ont été
remplies à la main (colonnes *_correct / *_corrects et resume_present_reel).

Convention de remplissage :
  - titre_correct, auteurs_corrects, encadrants_corrects, annee_correcte :
      valeur lue sur la couverture ; plusieurs personnes séparées par " ; " ;
      écrire ABSENT si le champ n'existe pas sur la couverture.
  - resume_present_reel : oui ou non (une section Résumé existe-t-elle dans le PDF ?).

Règles d'égalité (après normalisation : minuscules, sans accents ni ponctuation) :
  - titre       : chaînes identiques ;
  - personnes   : même ensemble de personnes, ordre des mots et des personnes ignoré,
                  grades (Pr., Dr., M., Mme...) et matricules ignorés ;
  - année       : mêmes années, quel que soit le séparateur (2025-2026 = 2025/2026) ;
  - résumé      : présence correctement signalée.
  - champ ABSENT : exact si le script n'a rien détecté.

Usage :
  python mesure_exactitude.py resultats_v2/echantillon_controle.csv
"""
import csv
import re
import sys
import unicodedata

CHAMPS = [
    ("titre", "titre_detecte", "titre_correct"),
    ("auteurs", "auteurs_detectes", "auteurs_corrects"),
    ("encadrants", "encadrants_detectes", "encadrants_corrects"),
    ("année", "annee_detectee", "annee_correcte"),
]
GRADES = re.compile(r"\b(pr|prof|professeur|dr|docteur|m|mr|mme|mlle|ing|monsieur|madame)\b\.?", re.I)
MATRICULE = re.compile(r"\b\d{2}[A-Z0O]{1,2}[0-9O]{3,5}\b", re.I)


def norm(s):
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    s = re.sub(r"[^\w\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def personnes(s):
    s = MATRICULE.sub(" ", s or "")
    s = GRADES.sub(" ", s)
    parts = [p for p in re.split(r";|\n|\bet\b|,", s) if norm(p)]
    return {" ".join(sorted(norm(p).split())) for p in parts}


def annees(s):
    return sorted(set(re.findall(r"(?:19|20)\d{2}", s or "")))


def exact(nom, detecte, correct):
    detecte, correct = (detecte or "").strip(), (correct or "").strip()
    if correct.upper() == "ABSENT":
        return detecte == ""
    if detecte == "":
        return False
    if nom == "titre":
        return norm(detecte) == norm(correct)
    if nom == "année":
        return annees(detecte) == annees(correct)
    return personnes(detecte) == personnes(correct)


def main(chemin):
    with open(chemin, encoding="utf-8-sig", newline="") as f:
        lignes = list(csv.DictReader(f, delimiter=";"))
    resultats = {}
    for nom, col_d, col_c in CHAMPS:
        remplies = [l for l in lignes if (l[col_c] or "").strip()]
        ok = sum(exact(nom, l[col_d], l[col_c]) for l in remplies)
        resultats[nom] = (ok, len(remplies))
    remplies = [l for l in lignes if (l["resume_present_reel"] or "").strip()]
    ok = sum(
        (bool((l["resume_page"] or "").strip() or (l["abstract_page"] or "").strip()))
        == (l["resume_present_reel"].strip().lower() == "oui")
        for l in remplies
    )
    resultats["résumé"] = (ok, len(remplies))

    print(f"Échantillon : {len(lignes)} PDF")
    print(f"{'champ':<12}{'exacts':>8}{'contrôlés':>12}{'exactitude':>13}")
    tot_ok = tot_n = 0
    for nom, (ok, n) in resultats.items():
        pct = f"{100 * ok / n:.1f} %" if n else "n/a"
        print(f"{nom:<12}{ok:>8}{n:>12}{pct:>13}")
        tot_ok += ok
        tot_n += n
    if tot_n:
        print(f"{'GLOBAL':<12}{tot_ok:>8}{tot_n:>12}{100 * tot_ok / tot_n:>12.1f} %")
        print("Cible O3 : au moins 55 % de champs exacts ->", "atteinte" if tot_ok / tot_n >= 0.55 else "non atteinte")
    manquants = sum(1 for l in lignes if not any((l[c] or "").strip() for _, _, c in CHAMPS))
    if manquants:
        print(f"Attention : {manquants} ligne(s) sans aucune valeur de référence (non comptées).")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
