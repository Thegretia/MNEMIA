#!/usr/bin/env python3
"""predictions.json de DÉTECTION : assembler, puis valider doc_id / boîtes / confiance.

(La classification a son propre fichier : une section `classification` ici est une erreur.)
Source de vérité : ai-service/axe1/contrats/predictions.schema.json (non modifié ici).

Sous-commande `valider`
  [schéma]       conformité au schéma du dépôt ;
  [règle]        erreurs : section `detection` absente, section `classification` présente,
                 boîte dégénérée (x1<=x0 ou y1<=y0), `confiance` absente (indispensable au
                 calcul de la mAP) ;
  [convention]   avertissements (CDC non encodé dans le schéma) : une seule boîte par classe
                 et par page, coordonnées entières, 4 décimales, `methode` hors {yolo, repli},
                 `modeles` vide ;
  [appariement]  avec data/documents.json : doublons (doc_id, page), doc_id orphelins (avec
                 suggestion), page hors de 1..nb_pages, documents « mémoire » du jeu attendu
                 sans prédiction ;
  [boîtes]       boîte qui dépasse la page (dimensions lues dans documents.json, tolérance
                 --tolerance-px).

Sous-commande `assembler` : convertit une source en predictions.json (enveloppe du contrat), puis le valide.
  --resultats F      dict {doc_id: [boîtes {classe, x0, y0, x1, y1, confiance}]}, format de
                     resultats/1_3_detection/predictions_validation_*.json (page et methode ajoutées) ;
  --predict-json F   liste écrite par yolo/predict.py (format CDC : label, bbox [x, y, w, h], score) ;
  --entrees A B …    fusion de fichiers déjà au format du contrat (clé = doc_id, page).
  Options de conversion (--resultats et --predict-json) : --une-par-classe garde la meilleure boîte par
  classe ; --arrondir applique le CDC §8.2 (pixels entiers, confiance à 4 décimales). Par défaut rien
  n'est supprimé ni arrondi : la liste complète des candidats sert à la courbe mAP.

Le jeu attendu se définit par --ids-attendus, sinon par --split / champ `jeu` SI documents.json
porte un champ `split`, sinon tous les documents (avertissements seulement).

Code de sortie : 0 s'il n'y a aucune erreur, 1 sinon.
"""

import argparse
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

RACINE_AXE1 = Path(__file__).resolve().parents[1]
RACINE_DEPOT = RACINE_AXE1.parents[1]
SCHEMA_PAR_DEFAUT = RACINE_AXE1 / "contrats" / "predictions.schema.json"


def documents_par_defaut() -> Path | None:
    """Manifeste de la chaîne (``chemins.manifeste`` de ``configs/axe1.yaml``) si MNEMIA_AXE1_DONNEES est défini."""
    if not os.environ.get("MNEMIA_AXE1_DONNEES"):
        return None
    sys.path.insert(0, str(RACINE_AXE1))
    from commun.config import charger_configuration

    chemin = charger_configuration().chemin("manifeste")
    return chemin if chemin.is_file() else None


def ids_du_decoupage(split: str) -> set[str] | None:
    """Identifiants d'une partie de ``decoupage.json`` (train = entraînement, val = validation) ; le test n'y est jamais lu."""
    if split not in {"train", "val"} or not os.environ.get("MNEMIA_AXE1_DONNEES"):
        return None
    sys.path.insert(0, str(RACINE_AXE1))
    from commun.config import charger_configuration

    chemin = charger_configuration().chemin("decoupages") / "decoupage.json"
    if not chemin.is_file():
        return None
    decoupage = json.loads(chemin.read_text(encoding="utf-8"))
    return set(decoupage["entrainement" if split == "train" else "validation"])


LABELS_CDC = {"titre": "THEME", "auteurs": "AUTEURS", "encadrants": "ENCADRANTS", "annee": "ANNEE"}
METHODES_CDC = {"yolo", "repli"}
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
        self.erreurs: list[str] = []
        self.avertissements: list[str] = []
        self.stats: dict[str, Any] = {}

    def erreur(self, msg):
        self.erreurs.append(msg)

    def avert(self, msg):
        self.avertissements.append(msg)

    @property
    def ok(self):
        return not self.erreurs


def _nombre(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _entier(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _echantillon(ids, n=8):
    ids = sorted(ids)
    suite = f" … (+{len(ids) - n})" if len(ids) > n else ""
    return ", ".join(ids[:n]) + suite


def _normaliser(doc_id):
    return re.sub(r"\.(jpe?g|png|pdf)$", "", str(doc_id).strip(), flags=re.I).upper()


def _split(valeur):
    return SPLITS.get(str(valeur).strip().lower()) if valeur is not None else None


def motif_doc_id(schema):
    try:
        return schema["properties"]["documents"]["items"]["properties"]["doc_id"]["pattern"]
    except (KeyError, TypeError):
        return None


def _entrees(data):
    brut = data.get("documents") if isinstance(data, dict) else None
    return [d for d in (brut if isinstance(brut, list) else []) if isinstance(d, dict) and isinstance(d.get("doc_id"), str)]


def _cle(entree):
    de = entree.get("detection")
    page = de.get("page") if isinstance(de, dict) else None
    return entree["doc_id"], page


# --------------------------------------------------------------------------- règles par entrée
def verifier_regles(doc, pre, rap, acc):
    if "classification" in doc:
        rap.erreur(f"[règle] {pre} : section `classification` présente ; elle va dans son propre fichier (pas dans la détection)")
    if "detection" not in doc:
        rap.erreur(f"[règle] {pre} : section `detection` absente")
        return
    de = doc["detection"]
    if not isinstance(de, dict):
        return
    if isinstance(de.get("methode"), str):
        acc["methodes"][de["methode"]] += 1
    boites = de.get("boites")
    if not isinstance(boites, list):
        return
    valides = [b for b in boites if isinstance(b, dict)]
    for b in valides:
        classe = b.get("classe")
        x0, y0, x1, y1 = (b.get(k) for k in ("x0", "y0", "x1", "y1"))  # type: Any, Any, Any, Any
        coords = (x0, y0, x1, y1)
        if all(_nombre(v) for v in coords):
            if x1 <= x0 or y1 <= y0:
                rap.erreur(f"[règle] {pre} · boîte {classe!r} dégénérée (x0={x0}, y0={y0}, x1={x1}, y1={y1}) : x1>x0 et y1>y0 attendus")
            if any(float(v) != int(v) for v in coords):
                acc["non_entieres"] += 1
        if "confiance" not in b:
            rap.erreur(f"[règle] {pre} · boîte {classe!r} sans `confiance` (requise pour classer les boîtes et calculer la mAP)")
        elif _nombre(b["confiance"]):
            acc["confiances"].append(b["confiance"])
            if round(b["confiance"], 4) != b["confiance"]:
                acc["trop_decimales"] += 1
        acc["par_classe"][classe] += 1
        acc["boites"] += 1
    if any(n > 1 for n in Counter(b.get("classe") for b in valides).values()):
        acc["multi"].append(doc.get("doc_id", pre))


def _chemin(err, data):
    p = list(err.path)
    if len(p) >= 2 and p[0] == "documents" and isinstance(p[1], int):
        try:
            ident = data["documents"][p[1]].get("doc_id", f"#{p[1]}")
        except (KeyError, IndexError, AttributeError, TypeError):
            ident = f"#{p[1]}"
        return f"{ident} · " + (".".join(str(x) for x in p[2:]) or "(entrée)")
    return ".".join(str(x) for x in p) or "(racine)"


def valider_fichier(chemin, schema, rap):
    """Valide un fichier (schéma + règles) ; renvoie (nom, données) ou None."""
    nom = Path(chemin).name
    try:
        data = json.loads(Path(chemin).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        rap.erreur(f"[fichier] {nom} : lecture impossible ({e})")
        return None
    for err in sorted(Draft202012Validator(schema).iter_errors(data), key=lambda e: [str(p) for p in e.path]):
        rap.erreur(f"[schéma] {nom} · {_chemin(err, data)} : {err.message}")
    acc: dict[str, Any] = {
        "methodes": Counter(),
        "non_entieres": 0,
        "trop_decimales": 0,
        "confiances": [],
        "par_classe": Counter(),
        "boites": 0,
        "multi": [],
    }
    if isinstance(data, dict):
        if isinstance(data.get("modeles"), dict) and not data["modeles"]:
            rap.avert(f"[convention] {nom} · modeles est vide : versions des poids non tracées (CDC §8.3 `versions`)")
        docs = data.get("documents")
        for i, d in enumerate(docs if isinstance(docs, list) else []):
            if isinstance(d, dict):
                verifier_regles(d, f"{nom} · {d.get('doc_id', f'#{i}')}", rap, acc)
    if acc["non_entieres"]:
        rap.avert(f"[convention] {nom} : {acc['non_entieres']} boîte(s) à coordonnées non entières (CDC §8.2 : pixels entiers)")
    if acc["trop_decimales"]:
        rap.avert(f"[convention] {nom} : {acc['trop_decimales']} confiance(s) à plus de 4 décimales (CDC §8.2)")
    if acc["multi"]:
        rap.avert(
            f"[convention] {nom} : {len(acc['multi'])} page(s) avec plusieurs boîtes pour une même classe "
            "(CDC §11.2 : une seule par classe et par page ; normal pour une courbe mAP, sinon assembler avec "
            f"--une-par-classe) : {_echantillon(acc['multi'], 4)}"
        )
    hors = {m for m in acc["methodes"] if m not in METHODES_CDC}
    if hors:
        rap.avert(f"[convention] {nom} : methode {sorted(hors)} hors du vocabulaire CDC {sorted(METHODES_CDC)}")
    conf = acc["confiances"]
    rap.stats["detection"] = {
        "boites": acc["boites"],
        "par_classe": dict(acc["par_classe"]),
        "confiance": {"min": min(conf), "moyenne": round(sum(conf) / len(conf), 4), "max": max(conf)} if conf else None,
    }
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
    ids = set()
    for ligne in Path(chemin).read_text(encoding="utf-8").splitlines():
        v = ligne.split(",")[0].strip().strip('"')
        if v and not v.startswith("#") and v != "doc_id":
            ids.add(v)
    return ids


# --------------------------------------------------------------------------- appariement
def verifier_appariement(nom, data, documents, rap, split=None, ids_attendus=None, motif=None, tolerance=1.0):
    regex = re.compile(motif) if motif else None
    entrees = _entrees(data)
    cles = [_cle(e) for e in entrees]
    for (i, p), n in Counter(cles).items():
        if n > 1:
            rap.erreur(f"[appariement] {nom} : détection en double pour {i}, page {p} ({n} fois)")
    ids_pred = {i for i, _ in cles}

    docs: dict[str, Any] = {}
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

    orphelines = ids_pred - set(docs)
    if orphelines:
        par_casse = {_normaliser(i): i for i in docs}
        par_hash: dict[str, Any] = {}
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

    # --- page et boîtes dans la page
    for e in entrees:
        d = docs.get(e["doc_id"])
        de = e.get("detection")
        if d is None or not isinstance(de, dict) or not _entier(de.get("page")):
            continue
        page, nb = de["page"], d.get("nb_pages")
        if _entier(nb) and not 1 <= page <= nb:
            rap.erreur(f"[appariement] {e['doc_id']} : page {page} hors de 1..{nb}")
            continue
        pages = {p.get("page"): p for p in d.get("pages", []) if isinstance(p, dict)}
        pg = pages.get(page)
        if pg is None or not _entier(pg.get("largeur")) or not _entier(pg.get("hauteur")):
            rap.avert(f"[appariement] {e['doc_id']} page {page} : dimensions absentes de documents.json, boîtes non contrôlées")
            continue
        W, H = pg["largeur"], pg["hauteur"]
        for b in de.get("boites", []):
            if (
                isinstance(b, dict)
                and all(_nombre(b.get(k)) for k in ("x0", "y0", "x1", "y1"))
                and (b["x1"] > W + tolerance or b["y1"] > H + tolerance)
            ):
                rap.erreur(
                    f"[boîtes] {e['doc_id']} p{page} · {b.get('classe')!r} (x1={b['x1']}, y1={b['y1']}) "
                    f"dépasse la page {W}×{H} : repli sur l'image d'origine oublié (YOLO travaille à 640 px) ?"
                )

    # --- jeu attendu : seuls les mémoires ont des boîtes de vérité
    strict, libelle = True, ""
    if ids_attendus is not None:
        inconnus = ids_attendus - set(docs)
        if inconnus:
            rap.erreur(f"[appariement] {len(inconnus)} id de --ids-attendus absents de documents.json : {_echantillon(inconnus)}")
        base, libelle = ids_attendus & set(docs), " du jeu attendu"
    elif split and any("split" in d for d in docs.values()):
        base, libelle = {i for i, d in docs.items() if _split(d.get("split")) == split}, f" du split {split!r}"
    else:
        if split:
            rap.avert(
                f"[appariement] split {split!r} demandé mais documents.json n'a pas de champ `split` : "
                "contrôle sur tous les documents (utiliser --ids-attendus pour restreindre)"
            )
        base, strict = set(docs), False
    cible = {i for i in base if docs[i].get("label", "memoire") == "memoire"}
    manquants = cible - ids_pred
    if manquants:
        (rap.erreur if strict else rap.avert)(
            f"[appariement] {len(manquants)} mémoire(s){libelle} sans détection : {_echantillon(manquants)}"
        )
    hors = (ids_pred & set(docs)) - base
    if strict and hors:
        rap.avert(f"[appariement] {len(hors)} détection(s) hors du jeu attendu : {_echantillon(hors)}")

    rap.stats.update(
        fichier=nom,
        jeu=data.get("jeu") if isinstance(data, dict) else None,
        modeles=data.get("modeles") if isinstance(data, dict) else None,
        entrees=len(entrees),
        documents_predits=len(ids_pred),
        documents=len(docs),
        apparies=len(ids_pred & set(docs)),
        orphelines=len(orphelines),
        memoires_attendus=len(cible) if strict else None,
        memoires_couverts=len(cible & ids_pred) if strict else None,
    )


# --------------------------------------------------------------------------- assemblage
def assembler_depuis_json(chemins, rap):
    modeles: dict[str, Any] = {}
    jeux: set[Any] = set()
    fusion: dict[Any, Any] = {}
    for chemin in chemins:
        nom = Path(chemin).name
        try:
            data = json.loads(Path(chemin).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            rap.erreur(f"[assemblage] {nom} : lecture impossible ({e})")
            continue
        if not isinstance(data, dict) or not isinstance(data.get("documents"), list):
            rap.erreur(f"[assemblage] {nom} : enveloppe du contrat attendue (objet avec `documents`)")
            continue
        if data.get("jeu") is not None:
            jeux.add(data["jeu"])
        for k, v in (data.get("modeles") or {}).items():
            if k in modeles and modeles[k] != v:
                rap.erreur(f"[assemblage] modeles.{k} diffère entre fichiers : {modeles[k]!r} / {v!r}")
            modeles[k] = v
        for entree in _entrees(data):
            cle = _cle(entree)
            if cle in fusion:
                rap.erreur(f"[assemblage] détection en double pour {cle[0]}, page {cle[1]} ({fusion[cle][0]} et {nom})")
            else:
                fusion[cle] = (nom, entree)
    if len(jeux) > 1:
        rap.erreur(f"[assemblage] champ `jeu` différent selon les fichiers : {sorted(jeux)}")
    entrees = [e for _, (_, e) in sorted(fusion.items(), key=lambda kv: (kv[0][0], kv[0][1] or 0))]
    return modeles, (jeux.pop() if len(jeux) == 1 else None), entrees


def _finaliser(boites, une_par_classe, arrondir):
    if une_par_classe:
        meilleures: dict[str, Any] = {}
        for b in boites:
            if b["classe"] not in meilleures or b["confiance"] > meilleures[b["classe"]]["confiance"]:
                meilleures[b["classe"]] = b
        boites = sorted(meilleures.values(), key=lambda b: -b["confiance"])
    if arrondir:  # après le choix de la meilleure boîte, pour ne pas fausser les égalités
        boites = [
            {
                **b,
                **{k: round(b[k]) for k in ("x0", "y0", "x1", "y1")},
                "confiance": round(b["confiance"], 4),
            }
            for b in boites
        ]
    return boites


def convertir_resultats(data, page, methode, une_par_classe, arrondir, rap):
    """{doc_id: [{classe, x0, y0, x1, y1, confiance}]} -> entrées du contrat."""
    if not isinstance(data, dict):
        rap.erreur("[assemblage] --resultats : objet {doc_id: [boîtes]} attendu")
        return []
    cles = ("x0", "y0", "x1", "y1", "confiance")
    entrees = []
    for doc_id, boites in data.items():
        if not isinstance(boites, list):
            rap.erreur(f"[assemblage] {doc_id} : liste de boîtes attendue")
            continue
        ok = []
        for n, b in enumerate(boites):
            manque = [k for k in ("classe", *cles) if not isinstance(b, dict) or k not in b]
            if manque:
                rap.erreur(f"[assemblage] {doc_id} boîte #{n} : champs absents {manque}")
            elif not all(_nombre(b[k]) for k in cles):
                rap.erreur(f"[assemblage] {doc_id} boîte #{n} : coordonnées ou confiance non numériques")
            else:
                ok.append({k: b[k] for k in ("classe", *cles)})
        entrees.append(
            {
                "doc_id": doc_id,
                "detection": {
                    "page": page,
                    "methode": methode,
                    "boites": _finaliser(ok, une_par_classe, arrondir),
                },
            }
        )
    return sorted(entrees, key=lambda e: e["doc_id"])


def convertir_predict(data, page, une_par_classe, arrondir, rap):
    """Liste écrite par yolo/predict.py (CDC §8.3) -> (modeles, entrées du contrat)."""
    if not isinstance(data, list):
        rap.erreur("[assemblage] --predict-json : liste d'objets attendue")
        return {}, []
    entrees, versions = [], set()
    for i, e in enumerate(data):
        if not isinstance(e, dict) or not isinstance(e.get("doc_id"), str) or not isinstance(e.get("boites"), list):
            rap.erreur(f"[assemblage] entrée #{i} : `doc_id` (chaîne) et `boites` (liste) attendus")
            continue
        boites: list[dict[str, Any]] = []
        for n, b in enumerate(e["boites"]):
            classe = LABELS_CDC.get(str(b.get("label"))) if isinstance(b, dict) else None
            bbox, score = (b.get("bbox"), b.get("score")) if isinstance(b, dict) else (None, None)
            if classe is None:
                label = b.get("label") if isinstance(b, dict) else b
                rap.erreur(f"[assemblage] {e['doc_id']} boîte #{n} : label inconnu {label!r} (attendu : {sorted(LABELS_CDC)})")
            elif not (isinstance(bbox, list) and len(bbox) == 4 and all(_nombre(v) for v in bbox)) or not _nombre(score):
                rap.erreur(f"[assemblage] {e['doc_id']} boîte #{n} : bbox [x, y, w, h] et score numériques attendus")
            else:
                x, y, w, h = bbox
                boites.append({"classe": classe, "x0": x, "y0": y, "x1": x + w, "y1": y + h, "confiance": score})
        v = (e.get("versions") or {}).get("detecteur") if isinstance(e.get("versions"), dict) else None
        if v:
            versions.add(v)
        methode = e.get("methode_detection") if isinstance(e.get("methode_detection"), str) else "yolo"
        entrees.append(
            {
                "doc_id": e["doc_id"],
                "detection": {
                    "page": page,
                    "methode": methode,
                    "boites": _finaliser(boites, une_par_classe, arrondir),
                },
            }
        )
    if len(versions) > 1:
        rap.avert(f"[assemblage] versions.detecteur différentes dans le fichier : {sorted(versions)} ; la première est retenue")
    modeles = {"detection": sorted(versions)[0]} if versions else {}
    return modeles, sorted(entrees, key=lambda e: e["doc_id"])


# --------------------------------------------------------------------------- affichage
def afficher(rap, max_details=10):
    print("=== predictions.json (détection) ===")
    s = rap.stats
    if "fichier" in s:
        print(f"{s['fichier']} : {s['entrees']} entrées · {s['documents_predits']} documents · jeu={s['jeu']!r} · modeles={s['modeles']}")
        print(f"Appariement avec documents.json ({s['documents']} documents) : {s['apparies']} appariés · {s['orphelines']} orphelins")
        if s["memoires_attendus"] is not None:
            print(f"  mémoires du jeu attendu couverts : {s['memoires_couverts']}/{s['memoires_attendus']}")
    d = s.get("detection")
    if d:
        print(f"Boîtes : {d['boites']} · par classe {d['par_classe']} · confiance {d['confiance']}")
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


def _rapport_json(rap, chemin):
    if chemin:
        Path(chemin).write_text(
            json.dumps(
                {
                    "ok": rap.ok,
                    "erreurs": rap.erreurs,
                    "avertissements": rap.avertissements,
                    "stats": rap.stats,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )


def _valider_complet(chemin, args, rap, schema):
    res = valider_fichier(chemin, schema, rap)
    documents = args.documents or documents_par_defaut()
    if res and documents:
        nom, data = res
        split = args.split or _split(data.get("jeu") if isinstance(data, dict) else None)
        ids = charger_ids(args.ids_attendus) if args.ids_attendus else None
        if ids is None and split and args.documents is None:
            ids = ids_du_decoupage(split)  # le manifeste de la chaîne ne porte pas de champ split
        verifier_appariement(
            nom,
            data,
            charger_documents(documents, rap),
            rap,
            split=split,
            ids_attendus=ids,
            motif=motif_doc_id(schema),
            tolerance=args.tolerance_px,
        )


def _options_communes(p):
    p.add_argument("--documents", type=Path, default=None, help="défaut : manifeste de la chaîne si MNEMIA_AXE1_DONNEES est défini")
    p.add_argument("--schema", type=Path, default=SCHEMA_PAR_DEFAUT)
    p.add_argument("--ids-attendus", type=Path, help="fichier d'identifiants (un par ligne) = jeu à couvrir")
    p.add_argument("--split", choices=["train", "val", "test"], help="défaut : déduit du champ `jeu`")
    p.add_argument("--tolerance-px", type=float, default=1.0, help="dépassement de page toléré, en pixels (défaut 1)")
    p.add_argument("--rapport-json", type=Path)
    p.add_argument("--max-details", type=int, default=10)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="commande", required=True)
    pv = sub.add_parser("valider", help="valide un predictions.json de détection")
    pv.add_argument("--predictions", required=True, type=Path)
    _options_communes(pv)
    pa = sub.add_parser("assembler", help="convertit/assemble puis valide un predictions.json de détection")
    pa.add_argument("--sortie", required=True, type=Path)
    src = pa.add_mutually_exclusive_group(required=True)
    src.add_argument("--resultats", type=Path, help="dict {doc_id: [boîtes]} (resultats/1_3_detection/predictions_validation_*.json)")
    src.add_argument("--predict-json", type=Path, help="liste écrite par yolo/predict.py")
    src.add_argument("--entrees", nargs="+", type=Path, help="fichiers au format du contrat à fusionner")
    pa.add_argument("--page", type=int, default=1, help="page détectée (défaut 1 = page de garde)")
    pa.add_argument("--methode", default="yolo", help="methode écrite pour --resultats (défaut yolo)")
    pa.add_argument("--une-par-classe", action="store_true", help="garder la meilleure boîte par classe")
    pa.add_argument("--arrondir", action="store_true", help="pixels entiers, confiance à 4 décimales (CDC §8.2)")
    pa.add_argument("--jeu", help="ex. validation")
    pa.add_argument("--modele", action="append", default=[], metavar="CLE=VALEUR", help="ex. detection=yolov8n_graine_11 (répétable)")
    _options_communes(pa)
    args = ap.parse_args(argv)

    rap = Rapport()
    schema = json.loads(args.schema.read_text(encoding="utf-8"))
    if args.commande == "valider":
        _valider_complet(args.predictions, args, rap, schema)
    else:
        modeles: dict[str, Any] = {}
        jeu: Any = None
        entrees: list[Any] = []
        if args.entrees:
            modeles, jeu, entrees = assembler_depuis_json(args.entrees, rap)
        else:
            source = args.resultats or args.predict_json
            try:
                brut = json.loads(source.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as e:
                rap.erreur(f"[assemblage] {source.name} : lecture impossible ({e})")
                brut = None
            if brut is not None and args.resultats:
                entrees = convertir_resultats(brut, args.page, args.methode, args.une_par_classe, args.arrondir, rap)
            elif brut is not None:
                modeles, entrees = convertir_predict(brut, args.page, args.une_par_classe, args.arrondir, rap)
        for kv in args.modele:
            k, _, v = kv.partition("=")
            modeles[k.strip()] = v.strip()
        jeu = args.jeu or jeu
        if rap.erreurs:
            print("Assemblage interrompu : aucun fichier écrit.")
        else:
            sortie = {"version_contrat": "1.0", "modeles": modeles, **({"jeu": jeu} if jeu else {}), "documents": entrees}
            args.sortie.write_text(json.dumps(sortie, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(f"Écrit : {args.sortie} ({len(entrees)} entrées)")
            _valider_complet(args.sortie, args, rap, schema)
    afficher(rap, args.max_details)
    _rapport_json(rap, args.rapport_json)
    return 0 if rap.ok else 1


if __name__ == "__main__":
    sys.exit(main())
