#!/usr/bin/env python3
"""Export : assembler extraction.json (1.4), le valider, puis produire catalogue.csv.

Contrats de référence (non modifiés ici) :
  ai-service/axe1/contrats/extraction.schema.json   forme de extraction.json
  ai-service/axe1/contrats/catalogue.contrat.json   colonnes, séparateurs, règle du catalogue
Les colonnes du CSV sont LUES dans le contrat, jamais codées en dur.

Sous-commandes
  assembler  fusionne un ou plusieurs extraction*.json (une entrée par doc_id) puis le valide.
  valider    valide un extraction.json : schéma, règles, appariement avec documents.json.
  catalogue  valide extraction.json puis écrit catalogue.csv (une ligne par doc_id), puis relit le CSV.
  exporter   assembler + valider + catalogue en une commande.
Rien n'est écrit en sortie (catalogue) si la validation échoue. Code de sortie : 0 sans erreur, 1 sinon.

Origine des colonnes du catalogue
  doc_id             extraction.json
  filename           documents.json (nom seul du champ fichier) ; vide si le document n'y figure pas
  theme, auteurs, encadrants, annee, resume
                     champs.<nom>.valeur ; listes jointes par `separateur_personnes` du contrat
  type_pdf           documents.json (champ type_pdf) ; vide si le document n'y figure pas
  source_extraction  extraction.json (champ source)
Champ inconnu : cellule vide. Valeurs normalisées en NFC, retours à la ligne et espaces multiples
réduits à un espace. CSV : UTF-8 sans BOM (--excel ajoute le BOM), RFC 4180 (fins de ligne CRLF).

Sans manifeste : --sans-documents (pas d'appariement, filename et type_pdf vides). Sans cette option, le manifeste de la
chaîne (chemins.manifeste de configs/axe1.yaml) est utilisé si MNEMIA_AXE1_DONNEES est défini.

Exemple, depuis ai-service/axe1 :
  python -m sous_axe_1_4_extraction.export_catalogue exporter \\
    --entrees resultats/1_4_extraction/extraction_validation.json \\
    --sortie-extraction /tmp/extraction.json --sortie-catalogue /tmp/catalogue.csv
"""

import argparse
import csv
import io
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from sous_axe_1_3_detection.predictions_detection import documents_par_defaut

RACINE_AXE1 = Path(__file__).resolve().parents[1]
SCHEMA_PAR_DEFAUT = RACINE_AXE1 / "contrats" / "extraction.schema.json"
CONTRAT_PAR_DEFAUT = RACINE_AXE1 / "contrats" / "catalogue.contrat.json"
PRIORITE_DEFAUT = "natif,ocr_tesseract,ocr_easyocr"
PERSONNES = ("auteurs", "encadrants")
CHAMPS_TEXTE = ("theme", "annee", "resume")
COLONNES_GEREES = {"doc_id", "filename", "type_pdf", "source_extraction", *PERSONNES, *CHAMPS_TEXTE}


class Rapport:
    def __init__(self):
        self.erreurs: list[str] = []
        self.avertissements: list[str] = []
        self.infos: list[str] = []
        self.stats: dict[str, Any] = {}

    def erreur(self, msg):
        self.erreurs.append(msg)

    def avert(self, msg):
        self.avertissements.append(msg)

    def info(self, msg):
        self.infos.append(msg)

    @property
    def ok(self):
        return not self.erreurs


def _nombre(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _echantillon(ids, n=6):
    ids = sorted(ids)
    suite = f" … (+{len(ids) - n})" if len(ids) > n else ""
    return ", ".join(ids[:n]) + suite


def _normaliser_id(doc_id):
    return re.sub(r"\.(jpe?g|png|pdf)$", "", str(doc_id).strip(), flags=re.I).upper()


def motif_doc_id(schema):
    try:
        return schema["properties"]["documents"]["items"]["properties"]["doc_id"]["pattern"]
    except (KeyError, TypeError):
        return None


def _entrees(data):
    brut = data.get("documents") if isinstance(data, dict) else None
    return [d for d in (brut if isinstance(brut, list) else []) if isinstance(d, dict) and isinstance(d.get("doc_id"), str)]


def _lire_json(chemin, rap, etiquette="fichier"):
    try:
        return json.loads(Path(chemin).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        rap.erreur(f"[{etiquette}] {Path(chemin).name} : lecture impossible ({e})")
        return None


# --------------------------------------------------------------------------- contrat du catalogue
def charger_contrat(chemin, rap):
    c = _lire_json(chemin, rap, "contrat")
    if not isinstance(c, dict):
        return None
    colonnes = c.get("colonnes")
    if not (isinstance(colonnes, list) and colonnes and all(isinstance(x, str) for x in colonnes)):
        rap.erreur("[contrat] catalogue.contrat.json : `colonnes` doit être une liste de noms non vide")
        return None
    if len(set(colonnes)) != len(colonnes):
        rap.erreur("[contrat] catalogue.contrat.json : colonnes en double")
    if str(c.get("encodage", "UTF-8")).upper().replace("_", "-") != "UTF-8":
        rap.erreur(f"[contrat] encodage {c.get('encodage')!r} non géré (UTF-8 attendu)")
    inconnues = [x for x in colonnes if x not in COLONNES_GEREES]
    if inconnues:
        rap.erreur(f"[contrat] colonne(s) {inconnues} non gérée(s) par l'export (gérées : {sorted(COLONNES_GEREES)})")
    sep = c.get("separateur", ",")
    if not isinstance(sep, str) or len(sep) != 1:
        rap.erreur(f"[contrat] separateur {sep!r} : un seul caractère attendu")
    sep_p = c.get("separateur_personnes", " ; ")
    if not isinstance(sep_p, str) or not sep_p:
        rap.erreur("[contrat] separateur_personnes : chaîne non vide attendue")
    return {"colonnes": colonnes, "separateur": sep, "separateur_personnes": sep_p}


# --------------------------------------------------------------------------- validation d'extraction.json
def _verifier_entree(e, pre, rap, acc):
    doc_id = e.get("doc_id", pre)
    if _nombre(e.get("nb_pages")) and e["nb_pages"] < 1:
        rap.erreur(f"[règle] {pre} : nb_pages={e['nb_pages']} (>= 1 attendu)")
    if _nombre(e.get("temps_cpu_s")) and e["temps_cpu_s"] < 0:
        rap.erreur(f"[règle] {pre} : temps_cpu_s négatif ({e['temps_cpu_s']})")
    champs = e.get("champs")
    if not isinstance(champs, dict):
        return
    for nom, c in champs.items():
        if not isinstance(c, dict):
            continue
        v, conf = c.get("valeur"), c.get("confiance")
        if nom in PERSONNES:
            if isinstance(v, str):
                rap.erreur(f"[règle] {pre} · champs.{nom}.valeur : liste de chaînes attendue, chaîne reçue")
            elif isinstance(v, list):
                for p in v:
                    if not isinstance(p, str):
                        rap.erreur(f"[règle] {pre} · champs.{nom}.valeur : élément non textuel {p!r}")
                    elif ";" in p:
                        acc["sep_dans_nom"].append(doc_id)
        elif nom in CHAMPS_TEXTE and isinstance(v, list):
            rap.erreur(f"[règle] {pre} · champs.{nom}.valeur : chaîne attendue, liste reçue")
        if v in ("", [], None) or (isinstance(v, list) and not any(isinstance(p, str) and p.strip() for p in v)):
            acc["vides"][nom] += 1
        textes = [v] if isinstance(v, str) else [p for p in v if isinstance(p, str)] if isinstance(v, list) else []
        if any(t != " ".join(t.split()) for t in textes):
            acc["non_normalise"].append(doc_id)
        if conf is not None and _nombre(conf) and not 0 <= conf <= 1:
            rap.erreur(f"[règle] {pre} · champs.{nom}.confiance={conf} hors de [0, 1]")
        if nom == "annee" and isinstance(v, str) and v and not re.fullmatch(r"[0-9]{4}", v):
            acc["annee_mal_formee"].append(doc_id)


def valider_extraction(chemin, schema, rap):
    """Valide extraction.json (schéma + règles). Renvoie (nom, données) ou None."""
    nom = Path(chemin).name
    data = _lire_json(chemin, rap)
    if data is None:
        return None
    for err in sorted(Draft202012Validator(schema).iter_errors(data), key=lambda e: [str(p) for p in e.path]):
        p = list(err.path)
        if len(p) >= 2 and p[0] == "documents" and isinstance(p[1], int):
            try:
                ident = data["documents"][p[1]].get("doc_id", f"#{p[1]}")
            except (KeyError, IndexError, AttributeError, TypeError):
                ident = f"#{p[1]}"
            lieu = f"{ident} · " + (".".join(str(x) for x in p[2:]) or "(entrée)")
        else:
            lieu = ".".join(str(x) for x in p) or "(racine)"
        rap.erreur(f"[schéma] {nom} · {lieu} : {err.message}")
    acc: dict[str, Any] = {"vides": Counter(), "non_normalise": [], "annee_mal_formee": [], "sep_dans_nom": []}
    entrees = _entrees(data)
    for e in entrees:
        _verifier_entree(e, f"{nom} · {e['doc_id']}", rap, acc)
    ids = Counter(e["doc_id"] for e in entrees)
    for i, n in ids.items():
        if n > 1:
            rap.erreur(f"[appariement] {nom} : doc_id en double : {i} ({n} fois) ; une seule ligne par doc_id est possible")
    for cle, msg in (
        ("non_normalise", "valeur(s) avec retour à la ligne ou espaces superflus (normalisées à l'export)"),
        ("annee_mal_formee", "année(s) qui ne sont pas 4 chiffres"),
        ("sep_dans_nom", "nom(s) de personne contenant « ; » (confondu avec le séparateur du catalogue)"),
    ):
        if acc[cle]:
            rap.avert(f"[convention] {nom} : {len(set(acc[cle]))} document(s) avec {msg} : {_echantillon(set(acc[cle]))}")
    sources = Counter(e.get("source") for e in entrees)
    rap.stats["extraction"] = {"fichier": nom, "documents": len(ids), "sources": dict(sources), "champs_vides": dict(acc["vides"])}
    rap.info(f"{nom} : {len(ids)} documents · sources {dict(sources)} · champs vides {dict(acc['vides'])}")
    return nom, data


def charger_documents(chemin, rap):
    data = _lire_json(chemin, rap)
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and isinstance(data.get("documents"), list):
        return data["documents"]
    if data is not None:
        rap.erreur(f"[fichier] {Path(chemin).name} : liste `documents` introuvable")
    return []


def charger_ids(chemin):
    ids = set()
    for ligne in Path(chemin).read_text(encoding="utf-8").splitlines():
        v = ligne.split(",")[0].strip().strip('"')
        if v and not v.startswith("#") and v != "doc_id":
            ids.add(v)
    return ids


def verifier_appariement(nom, data, documents, rap, ids_attendus=None, motif=None):
    """Appariement par doc_id avec documents.json. Renvoie le dict {doc_id: document}."""
    docs = {}
    for d in documents:
        if not isinstance(d, dict) or not isinstance(d.get("doc_id"), str):
            rap.erreur("[appariement] une entrée de documents.json n'a pas de doc_id (chaîne)")
            continue
        if d["doc_id"] in docs:
            rap.erreur(f"[appariement] doc_id en double dans documents.json : {d['doc_id']}")
        docs[d["doc_id"]] = d
    regex = re.compile(motif) if motif else None
    if regex:
        mal = [i for i in docs if not regex.match(i)]
        if mal:
            rap.avert(f"[appariement] {len(mal)} doc_id de documents.json hors motif {motif} : {_echantillon(mal)}")
    entrees = _entrees(data)
    ids = {e["doc_id"] for e in entrees}
    orphelines = ids - set(docs)
    if orphelines:
        par_casse = {_normaliser_id(i): i for i in docs}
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
            elif _normaliser_id(o) in par_casse:
                aides.append(f"{o} ≈ {par_casse[_normaliser_id(o)]} (casse/extension)")
        msg = f"[appariement] {len(orphelines)} doc_id d'extraction absents de documents.json : {_echantillon(orphelines)}"
        if regex:
            hors = [o for o in orphelines if not regex.match(o)]
            if hors:
                msg += f", dont {len(hors)} hors motif {motif}"
        if aides:
            msg += f", correspondances trouvées pour {len(aides)} : {_echantillon(aides, 3)}"
        rap.erreur(msg)

    # cohérences document par document
    pages_diff, natif_scan = [], []
    for e in entrees:
        d = docs.get(e["doc_id"])
        if not d:
            continue
        if isinstance(e.get("nb_pages"), int) and isinstance(d.get("nb_pages"), int) and e["nb_pages"] != d["nb_pages"]:
            pages_diff.append(e["doc_id"])
        if e.get("source") == "natif" and d.get("type_pdf") == "scan":
            natif_scan.append(e["doc_id"])
    if pages_diff:
        rap.avert(f"[appariement] {len(pages_diff)} document(s) dont nb_pages diffère de documents.json : {_echantillon(pages_diff)}")
    if natif_scan:
        rap.avert(
            f"[appariement] {len(natif_scan)} document(s) `scan` avec source `natif` "
            f"(un scan n'a pas de texte natif) : {_echantillon(natif_scan)}"
        )

    # couverture : seuls les mémoires ont une extraction
    if ids_attendus is not None:
        inconnus = ids_attendus - set(docs)
        if inconnus:
            rap.erreur(f"[appariement] {len(inconnus)} id de --ids-attendus absents de documents.json : {_echantillon(inconnus)}")
        base, strict = ids_attendus & set(docs), True
    else:
        base, strict = set(docs), False
    cible = {i for i in base if docs[i].get("label", "memoire") == "memoire"}
    manquants = cible - ids
    if manquants:
        (rap.erreur if strict else rap.avert)(
            f"[appariement] {len(manquants)} mémoire(s){' du jeu attendu' if strict else ''} sans extraction : {_echantillon(manquants)}"
        )
    rap.info(
        f"Appariement avec documents.json ({len(docs)} documents) : {len(ids & set(docs))} appariés · {len(orphelines)} orphelins"
        + (f" · mémoires du jeu attendu couverts : {len(cible & ids)}/{len(cible)}" if strict else "")
    )
    return docs


# --------------------------------------------------------------------------- assemblage
def assembler_extractions(chemins, conflit, priorite, rap):
    """Fusionne des extraction*.json : une entrée par doc_id. Renvoie (configuration, entrées triées)."""
    config: dict[str, Any] = {}
    candidats: dict[str, list[tuple[str, dict[str, Any]]]] = {}
    config_conflits: set[str] = set()
    for chemin in chemins:
        nom = Path(chemin).name
        data = _lire_json(chemin, rap, "assemblage")
        if data is None:
            continue
        if not isinstance(data, dict) or not isinstance(data.get("documents"), list):
            rap.erreur(f"[assemblage] {nom} : objet avec liste `documents` attendu")
            continue
        for k, v in (data.get("configuration") or {}).items():
            if k in config and config[k] != v:
                config_conflits.add(k)
            else:
                config.setdefault(k, v)
        for e in _entrees(data):
            candidats.setdefault(e["doc_id"], []).append((nom, e))
    if config_conflits:
        rap.avert(
            f"[assemblage] `configuration` diffère selon les fichiers pour : {sorted(config_conflits)} ; la première valeur est conservée"
        )
    rang = {s: i for i, s in enumerate(priorite)}
    inconnu = len(rang)
    entrees, resolus = [], 0
    for doc_id, cands in sorted(candidats.items()):
        if len(cands) == 1:
            entrees.append(cands[0][1])
            continue
        noms = ", ".join(f"{n} ({e.get('source')})" for n, e in cands)
        if conflit == "erreur":
            rap.erreur(f"[assemblage] {doc_id} présent {len(cands)} fois : {noms} (utiliser --conflit priorite pour trancher par source)")
            continue
        meilleur = min(rang.get(e.get("source"), inconnu) for _, e in cands)
        gagnants = [(n, e) for n, e in cands if rang.get(e.get("source"), inconnu) == meilleur]
        if len(gagnants) > 1:
            rap.erreur(f"[assemblage] {doc_id} : plusieurs entrées de même priorité, non départageables : {noms}")
            continue
        entrees.append(gagnants[0][1])
        resolus += 1
    if resolus:
        rap.info(f"Assemblage : {resolus} doc_id présents dans plusieurs fichiers, tranchés par priorité {list(priorite)}")
    return config, entrees


def ecrire_extraction(chemin, config, entrees):
    sortie = {"version_contrat": "1.0", **({"configuration": config} if config else {}), "documents": entrees}
    Path(chemin).write_text(json.dumps(sortie, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------- catalogue
def _nettoyer(texte, acc):
    n = " ".join(unicodedata.normalize("NFC", texte).split())
    if n != texte:
        acc["normalisees"] += 1
    return n


def construire_lignes(entrees, docs, contrat):
    acc: Counter[str] = Counter()
    lignes = []
    for e in sorted(entrees, key=lambda e: e["doc_id"]):
        meta = (docs or {}).get(e["doc_id"]) or {}
        ligne = []
        for col in contrat["colonnes"]:
            if col == "doc_id":
                v = e["doc_id"]
            elif col == "filename":
                v = re.split(r"[\\/]", str(meta.get("fichier") or ""))[-1]
            elif col == "type_pdf":
                v = meta.get("type_pdf") or ""
                acc["type_pdf_inconnu"] += not v
            elif col == "source_extraction":
                v = e.get("source") or ""
            else:
                val = ((e.get("champs") or {}).get(col) or {}).get("valeur")
                if isinstance(val, list):
                    morceaux = [m for m in (_nettoyer(p, acc) for p in val if isinstance(p, str)) if m]
                    v = contrat["separateur_personnes"].join(morceaux)
                else:
                    v = _nettoyer(val, acc) if isinstance(val, str) else ""
                acc["vides"] += not v
            ligne.append(v)
        lignes.append(ligne)
    return lignes, acc


def ecrire_csv(chemin, lignes, contrat, excel=False):
    with open(chemin, "w", encoding="utf-8-sig" if excel else "utf-8", newline="") as f:
        w = csv.writer(f, delimiter=contrat["separateur"], quoting=csv.QUOTE_MINIMAL, lineterminator="\r\n")
        w.writerow(contrat["colonnes"])
        w.writerows(lignes)


def verifier_catalogue(chemin, contrat, n_attendu, rap, excel=False):
    """Relit catalogue.csv : encodage, BOM, en-tête, nombre de colonnes, une ligne par doc_id."""
    brut = Path(chemin).read_bytes()
    a_bom = brut.startswith(b"\xef\xbb\xbf")
    if a_bom != excel:
        rap.erreur(f"[catalogue] BOM {'présent' if a_bom else 'absent'} alors que --excel est {'activé' if excel else 'désactivé'}")
    try:
        texte = brut.decode("utf-8-sig")
    except UnicodeDecodeError as e:
        rap.erreur(f"[catalogue] fichier non UTF-8 : {e}")
        return
    lignes = list(csv.reader(io.StringIO(texte, newline=""), delimiter=contrat["separateur"]))
    if not lignes or lignes[0] != contrat["colonnes"]:
        rap.erreur(f"[catalogue] en-tête {lignes[0] if lignes else None} ≠ colonnes du contrat {contrat['colonnes']}")
        return
    corps = lignes[1:]
    for i, ligne in enumerate(corps, start=2):
        if len(ligne) != len(contrat["colonnes"]):
            rap.erreur(f"[catalogue] ligne {i} : {len(ligne)} colonnes au lieu de {len(contrat['colonnes'])}")
    for ident, n in Counter(ligne[0] for ligne in corps if ligne).items():
        if n > 1:
            rap.erreur(f"[catalogue] doc_id en double : {ident} ({n} lignes)")
    if n_attendu is not None and len(corps) != n_attendu:
        rap.erreur(f"[catalogue] {len(corps)} ligne(s) pour {n_attendu} doc_id attendus")
    rap.stats["catalogue"] = {"fichier": Path(chemin).name, "lignes": len(corps), "bom": a_bom}


# --------------------------------------------------------------------------- orchestration
def _valider_complet(chemin_extraction, args, rap, schema):
    res = valider_extraction(chemin_extraction, schema, rap)
    documents, docs = None, None
    if not args.sans_documents:
        documents = args.documents or documents_par_defaut()
    if res:
        if documents:
            ids = charger_ids(args.ids_attendus) if args.ids_attendus else None
            docs = verifier_appariement(res[0], res[1], charger_documents(documents, rap), rap, ids, motif_doc_id(schema))
        else:
            rap.avert("[appariement] documents.json non utilisé (absent ou --sans-documents) : colonnes filename et type_pdf vides")
    return res, docs


def _produire_catalogue(res, docs, contrat, chemin, excel, rap):
    entrees = _entrees(res[1])
    lignes, acc = construire_lignes(entrees, docs, contrat)
    if acc["type_pdf_inconnu"]:
        rap.avert(
            f"[catalogue] {acc['type_pdf_inconnu']} ligne(s) sans type_pdf (document absent de documents.json) : cellule laissée vide"
        )
    ecrire_csv(chemin, lignes, contrat, excel)
    verifier_catalogue(chemin, contrat, len({e["doc_id"] for e in entrees}), rap, excel)
    rap.info(
        f"{Path(chemin).name} : {len(lignes)} ligne(s) · colonnes {contrat['colonnes']} · "
        f"{acc['normalisees']} valeur(s) normalisée(s) · {acc['vides']} cellule(s) de champ vide"
    )


def afficher(rap, max_details=10):
    print("=== Export extraction.json / catalogue.csv ===")
    for i in rap.infos:
        print(i)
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


def _options_communes(p):
    p.add_argument("--documents", type=Path, default=None, help="défaut : manifeste de la chaîne si MNEMIA_AXE1_DONNEES est défini")
    p.add_argument(
        "--sans-documents", action="store_true", help="ne pas lire documents.json : pas d'appariement, colonnes filename et type_pdf vides"
    )
    p.add_argument("--ids-attendus", type=Path, help="fichier d'identifiants (un par ligne) : mémoires à couvrir")
    p.add_argument("--schema", type=Path, default=SCHEMA_PAR_DEFAUT, help="schéma de extraction.json")
    p.add_argument("--contrat-catalogue", type=Path, default=CONTRAT_PAR_DEFAUT)
    p.add_argument("--rapport-json", type=Path)
    p.add_argument("--max-details", type=int, default=10)


def _options_assemblage(p):
    p.add_argument("--entrees", nargs="+", required=True, type=Path, help="extraction*.json à fusionner")
    p.add_argument("--conflit", choices=["erreur", "priorite"], default="erreur", help="doc_id présent dans plusieurs fichiers")
    p.add_argument("--priorite", default=PRIORITE_DEFAUT, help=f"ordre des `source` pour --conflit priorite (défaut {PRIORITE_DEFAUT})")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="commande", required=True)
    pa = sub.add_parser("assembler", help="fusionne et valide")
    _options_assemblage(pa)
    pa.add_argument("--sortie-extraction", required=True, type=Path)
    _options_communes(pa)
    pv = sub.add_parser("valider", help="valide un extraction.json")
    pv.add_argument("--extraction", required=True, type=Path)
    _options_communes(pv)
    pc = sub.add_parser("catalogue", help="valide extraction.json puis écrit catalogue.csv")
    pc.add_argument("--extraction", required=True, type=Path)
    pc.add_argument("--sortie-catalogue", required=True, type=Path)
    pc.add_argument("--excel", action="store_true", help="ajoute un BOM UTF-8 pour Excel")
    _options_communes(pc)
    pe = sub.add_parser("exporter", help="assembler + valider + catalogue")
    _options_assemblage(pe)
    pe.add_argument("--sortie-extraction", required=True, type=Path)
    pe.add_argument("--sortie-catalogue", required=True, type=Path)
    pe.add_argument("--excel", action="store_true")
    _options_communes(pe)
    args = ap.parse_args(argv)
    if args.sans_documents and args.documents:
        ap.error("--sans-documents et --documents s'excluent")

    rap = Rapport()
    schema = _lire_json(args.schema, rap, "schéma")
    contrat = charger_contrat(args.contrat_catalogue, rap) if args.commande in ("catalogue", "exporter") else None
    if schema is not None and rap.ok:
        extraction = getattr(args, "extraction", None)
        if args.commande in ("assembler", "exporter"):
            config, entrees = assembler_extractions(args.entrees, args.conflit, [s.strip() for s in args.priorite.split(",")], rap)
            if rap.ok:
                ecrire_extraction(args.sortie_extraction, config, entrees)
                rap.info(f"Écrit : {args.sortie_extraction} ({len(entrees)} documents)")
                extraction = args.sortie_extraction
            else:
                print("Assemblage interrompu : aucun fichier écrit.")
        if extraction is not None:
            res, docs = _valider_complet(extraction, args, rap, schema)
            if args.commande in ("catalogue", "exporter") and res and rap.ok and contrat:
                _produire_catalogue(res, docs, contrat, args.sortie_catalogue, args.excel, rap)
            elif args.commande in ("catalogue", "exporter") and not rap.ok:
                print("Validation en échec : catalogue non écrit.")
    afficher(rap, args.max_details)
    if args.rapport_json:
        bilan = {
            "ok": rap.ok,
            "erreurs": rap.erreurs,
            "avertissements": rap.avertissements,
            "infos": rap.infos,
            "stats": rap.stats,
        }
        args.rapport_json.write_text(json.dumps(bilan, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if rap.ok else 1


if __name__ == "__main__":
    sys.exit(main())
