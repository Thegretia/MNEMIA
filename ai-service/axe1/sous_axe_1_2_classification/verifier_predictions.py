#!/usr/bin/env python3
"""Valide un fichier predictions.json de CLASSIFICATION et son appariement par doc_id.

(La détection a son propre fichier, traité à part : une section `detection` ici est une erreur.)

Source de vérité : ai-service/axe1/contrats/predictions.schema.json (non modifié ici).

Contrôles :
  1. [schéma]      conformité au schéma du dépôt ;
  2. [règle]       ce que le schéma ne dit pas :
                     - erreurs : `classification` absente, section `detection` présente,
                       score hors de [0, 1] ;
                     - avertissements (règles du CDC non encodées dans le schéma) : 4 décimales,
                       repli sur le CNN si score_texte est null, label_predit cohérent avec seuil,
                       modalites cohérent avec les scores null, modeles vide ;
  3. [appariement] avec data/documents.json : doublons, prédictions orphelines (avec
                   suggestion de correspondance), documents attendus sans prédiction.

Le jeu attendu se définit, par ordre de priorité, par --ids-attendus (fichier d'identifiants),
puis par --split (ou le champ `jeu` du fichier) SI documents.json porte un champ `split`,
sinon tous les documents (avertissements seulement).

Code de sortie : 0 s'il n'y a aucune erreur, 1 sinon.

Exemple :
  python verifier_predictions.py --predictions resultats/1_2_classification/predictions_validation_regle.json \\
      --documents data/documents.json --ids-attendus data/ids_validation.txt
"""

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import TypeGuard

from jsonschema import Draft202012Validator

RACINE_AXE1 = Path(__file__).resolve().parents[1]
RACINE_DEPOT = RACINE_AXE1.parents[1]
SCHEMA_PAR_DEFAUT = RACINE_AXE1 / "contrats" / "predictions.schema.json"
DOCUMENTS_PAR_DEFAUT = RACINE_DEPOT / "data" / "documents.json"
# Vocabulaires de split rencontrés : CDC/README « val », règles d'identifiants « validation »
SPLITS = {
    "train": "train",
    "entrainement": "train",
    "apprentissage": "train",
    "val": "val",
    "valid": "val",
    "validation": "val",
    "test": "test",
}


class Rapport:
    def __init__(self):
        self.erreurs = []
        self.avertissements = []
        self.stats = {}

    def erreur(self, msg):
        self.erreurs.append(msg)

    def avert(self, msg):
        self.avertissements.append(msg)

    @property
    def ok(self):
        return not self.erreurs


def _nombre(v: object) -> TypeGuard[int | float]:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _echantillon(ids, n=8):
    ids = sorted(ids)
    suite = f" … (+{len(ids) - n})" if len(ids) > n else ""
    return ", ".join(ids[:n]) + suite


def _normaliser(doc_id):
    return re.sub(r"\.(jpe?g|png|pdf)$", "", str(doc_id).strip(), flags=re.I).upper()


def _split(valeur):
    return SPLITS.get(str(valeur).strip().lower()) if valeur is not None else None


def motif_doc_id(schema):
    """Motif du doc_id lu dans le schéma (jamais codé en dur)."""
    try:
        return schema["properties"]["documents"]["items"]["properties"]["doc_id"]["pattern"]
    except (KeyError, TypeError):
        return None


# --------------------------------------------------------------------------- règles
def verifier_regles(doc, pre, rap):
    """Règles par document. `pre` = préfixe « fichier · doc_id » des messages."""
    if "detection" in doc:
        rap.erreur(f"[règle] {pre} : section `detection` présente ; elle va dans son propre fichier (pas dans la classification)")
    cl = doc.get("classification")
    if "classification" not in doc:
        rap.erreur(f"[règle] {pre} : section `classification` absente")
        return
    if not isinstance(cl, dict):
        return
    sc, st, sf = cl.get("score_cnn"), cl.get("score_texte"), cl.get("score_fusion")
    for champ in ("score_cnn", "score_texte", "score_fusion"):
        v = cl.get(champ)
        if _nombre(v):
            if not 0 <= v <= 1:
                rap.erreur(f"[règle] {pre} · classification.{champ}={v} hors de [0, 1]")
            elif round(v, 4) != v:
                rap.avert(f"[règle] {pre} · classification.{champ}={v} : plus de 4 décimales (CDC §8.2)")
    if "score_texte" in cl and st is None and _nombre(sc) and _nombre(sf) and sf != sc:
        rap.avert(
            f"[règle] {pre} · score_texte null mais score_fusion ({sf}) ≠ score_cnn ({sc}) : "
            "la fusion devrait se rabattre sur le CNN (CDC §8.3)"
        )
    seuil, label = cl.get("seuil"), cl.get("label_predit")
    if _nombre(sf) and _nombre(seuil) and label in ("memoire", "autre"):
        attendu = "memoire" if sf >= seuil else "autre"
        if label != attendu:
            rap.avert(
                f"[règle] {pre} · label_predit={label!r} alors que score_fusion={sf} "
                f"{'≥' if sf >= seuil else '<'} seuil={seuil} (convention « ≥ seuil » supposée)"
            )
    mod = cl.get("modalites")
    if isinstance(mod, list):
        if "texte" in mod and "score_texte" in cl and st is None:
            rap.avert(f"[règle] {pre} · modalites contient 'texte' mais score_texte est null")
        if "image" in mod and "score_cnn" in cl and sc is None:
            rap.avert(f"[règle] {pre} · modalites contient 'image' mais score_cnn est null")


def _chemin(err, data):
    p = list(err.path)
    if len(p) >= 2 and p[0] == "documents" and isinstance(p[1], int):
        try:
            ident = data["documents"][p[1]].get("doc_id", f"#{p[1]}")
        except (KeyError, IndexError, AttributeError, TypeError):
            ident = f"#{p[1]}"
        reste = ".".join(str(x) for x in p[2:]) or "(entrée)"
        return f"{ident} · {reste}"
    return ".".join(str(x) for x in p) or "(racine)"


def valider_fichier(chemin, schema, rap):
    """Charge un fichier, le valide (schéma + règles) et renvoie (nom, données) ou None."""
    nom = Path(chemin).name
    try:
        data = json.loads(Path(chemin).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        rap.erreur(f"[fichier] {nom} : lecture impossible ({e})")
        return None
    for err in sorted(Draft202012Validator(schema).iter_errors(data), key=lambda e: [str(p) for p in e.path]):
        rap.erreur(f"[schéma] {nom} · {_chemin(err, data)} : {err.message}")
    if isinstance(data, dict):
        if isinstance(data.get("modeles"), dict) and not data["modeles"]:
            rap.avert(f"[règle] {nom} · modeles est vide : versions des poids non tracées (CDC §8.3 `versions`)")
        docs = data.get("documents")
        for i, d in enumerate(docs if isinstance(docs, list) else []):
            if isinstance(d, dict):
                verifier_regles(d, f"{nom} · {d.get('doc_id', f'#{i}')}", rap)
    return nom, data


# --------------------------------------------------------------------------- entrées annexes
def charger_documents(chemin, rap):
    try:
        data = json.loads(Path(chemin).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        rap.erreur(f"[fichier] {Path(chemin).name} : lecture impossible ({e})")
        return []
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and isinstance(data.get("documents"), list):
        return data["documents"]
    rap.erreur(f"[fichier] {Path(chemin).name} : liste `documents` introuvable")
    return []


def charger_ids(chemin):
    """Un identifiant par ligne (ou 1re colonne d'un CSV ; en-tête `doc_id` et # ignorés)."""
    ids = set()
    for ligne in Path(chemin).read_text(encoding="utf-8").splitlines():
        v = ligne.split(",")[0].strip().strip('"')
        if v and not v.startswith("#") and v != "doc_id":
            ids.add(v)
    return ids


# --------------------------------------------------------------------------- appariement
def verifier_appariement(nom, data, documents, rap, split=None, ids_attendus=None, motif=None):
    regex = re.compile(motif) if motif else None
    brut = data.get("documents") if isinstance(data, dict) else None
    entrees = [d for d in (brut if isinstance(brut, list) else []) if isinstance(d, dict) and isinstance(d.get("doc_id"), str)]
    ids = [d["doc_id"] for d in entrees]
    for i, n in Counter(ids).items():
        if n > 1:
            rap.erreur(f"[appariement] {nom} : doc_id en double : {i} ({n} fois)")
    ids_pred = set(ids)

    docs = {}
    for d in documents:
        if not isinstance(d, dict) or not isinstance(d.get("doc_id"), str):
            rap.erreur("[appariement] une entrée de documents.json n'a pas de doc_id (chaîne)")
            continue
        if d["doc_id"] in docs:
            rap.erreur(f"[appariement] doc_id en double dans documents.json : {d['doc_id']}")
        docs[d["doc_id"]] = d
    if regex:
        mal = [i for i in docs if not regex.match(i)]
        if mal:
            rap.avert(f"[appariement] {len(mal)} doc_id de documents.json hors motif {motif} : {_echantillon(mal)}")

    # --- orphelines, avec aide à la correspondance
    orphelines = ids_pred - set(docs)
    if orphelines:
        par_casse = {_normaliser(i): i for i in docs}
        # Ancien schéma DOC-<sha256[:16]> (abandonné le 18/12) : aide à la conversion vers MNM-XXXXXX.
        par_hash: dict[str, list[str]] = {}
        for i, d in docs.items():
            sha = d.get("sha256")
            if isinstance(sha, str) and len(sha) >= 16:
                par_hash.setdefault("DOC-" + sha[:16].lower(), []).append(i)
        aides = []
        for o in sorted(orphelines):
            cle = "DOC-" + o[4:].lower() if o.upper().startswith("DOC-") else None
            if cle in par_hash:
                aides.append(f"{o} = {'/'.join(sorted(par_hash[cle]))} (via sha256)")
            elif _normaliser(o) in par_casse:
                aides.append(f"{o} ≈ {par_casse[_normaliser(o)]} (casse/extension)")
        msg = f"[appariement] {len(orphelines)} doc_id de prédictions absents de documents.json : {_echantillon(orphelines)}"
        if regex:
            hors = [o for o in orphelines if not regex.match(o)]
            if hors:
                msg += f" — dont {len(hors)} hors motif {motif} (ancien schéma d'identifiants)"
        if aides:
            msg += f" — correspondances trouvées pour {len(aides)} : {_echantillon(aides, 4)}"
        rap.erreur(msg)

    # --- jeu attendu
    strict, libelle = True, ""
    if ids_attendus is not None:
        inconnus = ids_attendus - set(docs)
        if inconnus:
            rap.erreur(f"[appariement] {len(inconnus)} id de --ids-attendus absents de documents.json : {_echantillon(inconnus)}")
        cible, libelle = ids_attendus & set(docs), " du jeu attendu"
    elif split and any("split" in d for d in docs.values()):
        cible, libelle = {i for i, d in docs.items() if _split(d.get("split")) == split}, f" du split {split!r}"
    else:
        if split:
            rap.avert(
                f"[appariement] split {split!r} demandé mais documents.json n'a pas de champ `split` : "
                "contrôle sur tous les documents (utiliser --ids-attendus pour restreindre)"
            )
        cible, strict = set(docs), False

    manquants = cible - ids_pred
    if manquants:
        (rap.erreur if strict else rap.avert)(
            f"[appariement] {len(manquants)} document(s){libelle} sans prédiction : {_echantillon(manquants)}"
        )
    hors = (ids_pred & set(docs)) - cible
    if strict and hors:
        rap.avert(f"[appariement] {len(hors)} prédiction(s) hors du jeu attendu : {_echantillon(hors)}")

    rap.stats.update(
        fichier=nom,
        jeu=data.get("jeu") if isinstance(data, dict) else None,
        modeles=data.get("modeles") if isinstance(data, dict) else None,
        predictions=len(ids_pred),
        documents=len(docs),
        apparies=len(ids_pred & set(docs)),
        orphelines=len(orphelines),
        jeu_attendu=len(cible) if strict else None,
        couverts=len(cible & ids_pred) if strict else None,
    )


# --------------------------------------------------------------------------- affichage
def afficher(rap, max_details=10):
    print("=== Validation de predictions.json (classification) ===")
    s = rap.stats
    if "fichier" in s:
        print(f"{s['fichier']} : {s['predictions']} documents · jeu={s['jeu']!r} · modeles={s['modeles']}")
        print(f"Appariement avec documents.json ({s['documents']} documents) : {s['apparies']} appariés · {s['orphelines']} orphelins")
        if s["jeu_attendu"] is not None:
            print(f"  couverture du jeu attendu : {s['couverts']}/{s['jeu_attendu']}")
    else:
        print("(appariement ignoré : pas de documents.json)")
    for titre, msgs in (("ERREURS", rap.erreurs), ("AVERTISSEMENTS", rap.avertissements)):
        if not msgs:
            continue
        print(f"\n{titre} ({len(msgs)})")
        groupes: dict[str, list[str]] = {}
        for m in msgs:
            groupes.setdefault(m.split("]")[0] + "]", []).append(m)
        for liste in groupes.values():
            for m in liste[:max_details]:
                print("  -", m)
            if len(liste) > max_details:
                print(f"  … et {len(liste) - max_details} autre(s) du même type")
    print("\nRésultat :", "OK" if rap.ok else "ÉCHEC")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--predictions", required=True, type=Path)
    ap.add_argument("--documents", type=Path, default=None, help=f"défaut : {DOCUMENTS_PAR_DEFAUT} s'il existe")
    ap.add_argument("--schema", type=Path, default=SCHEMA_PAR_DEFAUT)
    ap.add_argument("--ids-attendus", type=Path, help="fichier d'identifiants (un par ligne) = jeu à couvrir")
    ap.add_argument("--split", choices=["train", "val", "test"], help="défaut : déduit du champ `jeu`")
    ap.add_argument("--rapport-json", type=Path)
    ap.add_argument("--max-details", type=int, default=10)
    args = ap.parse_args(argv)

    rap = Rapport()
    schema = json.loads(args.schema.read_text(encoding="utf-8"))
    res = valider_fichier(args.predictions, schema, rap)
    documents = args.documents or (DOCUMENTS_PAR_DEFAUT if DOCUMENTS_PAR_DEFAUT.exists() else None)
    if res and documents:
        nom, data = res
        split = args.split or _split(data.get("jeu") if isinstance(data, dict) else None)
        ids = charger_ids(args.ids_attendus) if args.ids_attendus else None
        verifier_appariement(nom, data, charger_documents(documents, rap), rap, split=split, ids_attendus=ids, motif=motif_doc_id(schema))

    afficher(rap, args.max_details)
    if args.rapport_json:
        args.rapport_json.write_text(
            json.dumps(
                {"ok": rap.ok, "erreurs": rap.erreurs, "avertissements": rap.avertissements, "stats": rap.stats},
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
    return 0 if rap.ok else 1


if __name__ == "__main__":
    sys.exit(main())
