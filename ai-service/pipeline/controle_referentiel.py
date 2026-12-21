"""Contrôle et gel du référentiel de labels et transcriptions (sous-axe 1.1, tâches Tsague).

  python controle_referentiel.py controler --csv referentiel.csv
        [--labels DOSSIER_LABELS_YOLO] [--manifest manifest.csv] [--test test.txt]
  python controle_referentiel.py figer --csv referentiel.csv --version v1 --out DOSSIER
        [mêmes options facultatives]

Le CSV contient des noms de personnes : il reste privé, jamais sur GitHub.
`figer` n'écrit rien s'il reste une erreur ; il produit un résumé SANS noms.
Code de sortie : 0 sans erreur, 1 sinon.
"""
import argparse
import csv
import hashlib
import re
import sys
from collections import Counter
from pathlib import Path

ZONES = ["theme", "auteurs", "encadrants", "annee"]  # = classes YOLO, ordre figé
COLONNES = ["document_id", "source_kind", "document_type",
            "theme_brut", "theme", "auteurs_brut", "auteurs",
            "encadrants_brut", "encadrants", "annee_brut", "annee",
            "zones_presentes", "statut_verification", "ambiguite",
            "verifie_par", "date_verification"]
SOURCES = {"real", "synthetic"}
TYPES = {"memoire", "autre"}
STATUTS = {"a_verifier", "valide", "ambigu", "rejete"}
ID_OK = re.compile(r"^(DOC-[0-9a-f]{16}|MNM-\d{6})$")
PAGE = re.compile(r"_p\d+$")


def lire_csv(chemin):
    texte = Path(chemin).read_text(encoding="utf-8-sig")
    premiere = texte.splitlines()[0] if texte.strip() else ""
    delim = ";" if premiere.count(";") > premiere.count(",") else ","
    return list(csv.DictReader(texte.splitlines(), delimiter=delim)), delim


def vide(v):
    return v is None or not str(v).strip()


def zones_yolo(dossier, doc):
    for nom in (doc, f"{doc}_p1"):
        f = Path(dossier) / f"{nom}.txt"
        if f.exists():
            z = set()
            for l in f.read_text(encoding="utf-8").splitlines():
                if l.strip():
                    z.add(ZONES[int(l.split()[0])])
            return z
    return None


def controler(a):
    erreurs, avert = [], []
    lignes, _ = lire_csv(a.csv)
    if not lignes:
        return ["CSV vide"], [], {}
    manquantes = [c for c in COLONNES if c not in lignes[0]]
    if manquantes:
        return [f"colonnes manquantes : {manquantes}"], [], {}

    test = set()
    if a.test:
        test = {l.strip() for l in Path(a.test).read_text(encoding="utf-8").splitlines() if l.strip()}
    manifest = {}
    if a.manifest:
        manifest = {r["document_id"]: r for r in lire_csv(a.manifest)[0]}

    vus = set()
    for n, r in enumerate(lignes, 2):  # ligne 1 = en-tête
        doc = (r["document_id"] or "").strip()
        eti = f"ligne {n} ({doc or '?'})"
        if not doc:
            erreurs.append(f"ligne {n} : document_id vide")
            continue
        if doc in vus:
            erreurs.append(f"{eti} : document_id en double")
        vus.add(doc)
        if not ID_OK.match(doc):
            avert.append(f"{eti} : format d'identifiant inhabituel")
        if PAGE.sub("", doc) in test or doc in test:
            erreurs.append(f"{eti} : document du test scellé")
        if r["source_kind"] not in SOURCES:
            erreurs.append(f"{eti} : source_kind doit être {sorted(SOURCES)}")
        if r["document_type"] not in TYPES:
            erreurs.append(f"{eti} : document_type doit être {sorted(TYPES)}")
        statut = r["statut_verification"]
        if statut not in STATUTS:
            erreurs.append(f"{eti} : statut_verification doit être {sorted(STATUTS)}")

        zones = {z.strip() for z in re.split(r"[|;,]", r["zones_presentes"] or "") if z.strip()}
        inconnues = zones - set(ZONES)
        if inconnues:
            erreurs.append(f"{eti} : zones inconnues {sorted(inconnues)}")
        if r["document_type"] == "autre" and zones:
            erreurs.append(f"{eti} : un document « autre » n'a pas de zones")

        for z in ZONES:
            brut, norm = r[f"{z}_brut"], r[z]
            if z in zones:
                if statut == "valide" and (vide(brut) or vide(norm)):
                    erreurs.append(f"{eti} : zone {z} présente mais valeur brute ou normalisée vide")
            elif not vide(brut) or not vide(norm):
                erreurs.append(f"{eti} : zone {z} absente mais valeur renseignée")
        if not vide(r["annee"]) and not re.match(r"^\d{4}(-\d{4})?$", r["annee"].strip()):
            erreurs.append(f"{eti} : annee normalisée doit être AAAA ou AAAA-AAAA")
        if not vide(r["annee"]) and not vide(r["annee_brut"]):
            if r["annee"].strip()[:4] not in r["annee_brut"]:
                erreurs.append(f"{eti} : annee_brut ne contient pas l'année normalisée")
        for z in ("theme", "annee"):
            if re.match(r"^\s*(th[eè]me|ann[ée]e)", r[z] or "", re.I):
                avert.append(f"{eti} : {z} normalisé semble contenir le libellé (à retirer)")
        if statut == "ambigu" and vide(r["ambiguite"]):
            erreurs.append(f"{eti} : statut ambigu sans description dans ambiguite")
        if statut == "valide" and vide(r["verifie_par"]):
            erreurs.append(f"{eti} : statut valide sans verifie_par")

        if a.labels and statut == "valide":
            attendu = zones_yolo(a.labels, doc)
            if attendu is None:
                avert.append(f"{eti} : pas de label YOLO trouvé")
            elif attendu != zones:
                erreurs.append(f"{eti} : zones {sorted(zones)} différentes du label YOLO {sorted(attendu)}")
        if manifest:
            m = manifest.get(doc)
            if m is None:
                erreurs.append(f"{eti} : absent du manifeste")
            else:
                for c in ("source_kind", "document_type"):
                    if not vide(m.get(c)) and m[c] != r[c]:
                        erreurs.append(f"{eti} : {c} = {r[c]} mais manifeste = {m[c]}")

    stats = {"documents": len(lignes),
             "document_type": dict(Counter(r["document_type"] for r in lignes)),
             "source_kind": dict(Counter(r["source_kind"] for r in lignes)),
             "statut": dict(Counter(r["statut_verification"] for r in lignes))}
    return erreurs, avert, stats


def afficher(erreurs, avert, stats):
    for e in erreurs:
        print("ERREUR :", e)
    for w in avert:
        print("avertissement :", w)
    print("Résumé :", stats)
    t = stats.get("document_type", {})
    if t.get("memoire") and t.get("autre"):
        print(f"Équilibre mémoire/autre : {t['memoire']}/{t['autre']}")
    elif stats:
        print("ATTENTION : une seule classe présente (mémoire ou autre) ; signale le déficit.")
    print(f"{len(erreurs)} erreur(s), {len(avert)} avertissement(s).")


def figer(a):
    erreurs, avert, stats = controler(a)
    afficher(erreurs, avert, stats)
    if erreurs:
        sys.exit("Gel refusé : corrige les erreurs d'abord.")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    cible = out / f"referentiel_{a.version}.csv"
    if cible.exists():
        sys.exit(f"{cible} existe déjà : choisis une autre version.")
    contenu = Path(a.csv).read_bytes()
    cible.write_bytes(contenu)
    h = hashlib.sha256(contenu).hexdigest()
    ids = sorted(r["document_id"] for r in lire_csv(a.csv)[0])
    (out / f"referentiel_{a.version}.sha256").write_text(f"{h}  {cible.name}\n", encoding="utf-8")
    (out / f"referentiel_{a.version}_resume.md").write_text(
        f"# Référentiel {a.version} (résumé sans noms)\n\n"
        f"- Documents : {stats['documents']}\n- Types : {stats['document_type']}\n"
        f"- Provenance : {stats['source_kind']}\n- Statuts : {stats['statut']}\n"
        f"- SHA-256 du CSV : {h}\n- Empreinte des ids : "
        f"{hashlib.sha256(chr(10).join(ids).encode()).hexdigest()[:16]}\n"
        f"- Avertissements au gel : {len(avert)}\n", encoding="utf-8")
    print(f"Gelé : {cible} (SHA-256 {h[:16]}...). Le CSV reste privé ; seul le résumé peut être versionné.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    for nom in ("controler", "figer"):
        p = sp.add_parser(nom)
        p.add_argument("--csv", required=True)
        p.add_argument("--labels")
        p.add_argument("--manifest")
        p.add_argument("--test")
        if nom == "figer":
            p.add_argument("--version", required=True)
            p.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.cmd == "controler":
        e, w, s = controler(a)
        afficher(e, w, s)
        sys.exit(1 if e else 0)
    figer(a)
