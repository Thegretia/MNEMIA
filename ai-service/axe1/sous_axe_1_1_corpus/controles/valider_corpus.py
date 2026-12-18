#!/usr/bin/env python3
"""valider_corpus.py : contrôle automatique du corpus MNEMIA (sous-axe 1.1).

Vérifie, pour chaque document déclaré dans le manifeste :
  1. les champs obligatoires et leurs valeurs (doc_id, split, type, origine) ;
  2. le chemin (relatif, POSIX, sans « .. », qui reste dans la racine) ;
  3. le fichier (existe, non vide, <= 50 Mo, format réel par signature) ;
  4. la lisibilité (image ouvrable, PDF non tronqué) ;
  5. l'empreinte SHA-256 (comparée au manifeste et/ou à MANIFEST.sha256) ;
  6. les garde-fous : origine synthétique, aucune adresse e-mail, doublons.

Sorties : un journal d'exécution (logs/*.log), un rapport JSON (logs/*.json)
et un code de sortie (0 = corpus valide, 1 = erreurs, 2 = usage incorrect).

Exemples :
    python valider_corpus.py --racine data --manifeste data/documents.json
    python valider_corpus.py --racine donnees --manifeste manifest.csv \
        --phase inventaire --doc-id-regex "^DOC-[0-9a-f]{16}$"
    python valider_corpus.py --racine data --manifeste data/documents.json \
        --ecrire-empreintes data/MANIFEST.sha256
    python valider_corpus.py --racine data --manifeste data/documents.json \
        --empreintes data/MANIFEST.sha256
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import logging
import re
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path, PurePosixPath, PureWindowsPath

VERSION_SCRIPT = "1.1"

# --- Règles issues du cahier des charges ------------------------------------
MAX_OCTETS = 50 * 1024 * 1024                      # 50 Mo par fichier (TS01)
SIGNATURES = [                                     # format lu dans les octets,
    (b"%PDF", "pdf"),                              # jamais déduit de l'extension
    (b"\xff\xd8\xff", "jpg"),
    (b"\x89PNG\r\n\x1a\n", "png"),
]
EXTENSIONS = {".pdf": "pdf", ".jpg": "jpg", ".jpeg": "jpg", ".png": "png"}
DOC_ID_CAHIER_RE = re.compile(r"^S[0-9]{2}_[MA]_[0-9]{4}_[0-9]{3}$")  # cahier v5.0 §6.4
DOC_ID_RE = DOC_ID_CAHIER_RE            # regex active (modifiable avec --doc-id-regex)
SPLITS = {"train", "val", "test"}
TYPES = {"memoire", "autre"}
CHAMPS_COMPLETS = ("doc_id", "chemin", "split", "type_reel", "origine")
CHAMPS_INVENTAIRE = ("doc_id", "chemin")        # phase « inventaire » : étiquettes pas encore posées
CHAMPS_OBLIGATOIRES = CHAMPS_COMPLETS           # champs exigés (modifiable avec --phase)

# Deux vocabulaires coexistent dans les documents du projet : on accepte les deux.
ALIAS_CHAMPS = {"document_id": "doc_id", "chemin_relatif": "chemin",
                "source_kind": "origine", "document_type": "type_reel"}
ALIAS_VALEURS = {"origine": {"synthetic": "synthetique", "real": "reel"}}
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
EXTENSIONS_NEUTRES = {".json", ".csv", ".sha256", ".log", ".md", ".txt", ".yaml", ".yml"}
SHA_RE = re.compile(r"^[0-9a-f]{64}$")

log = logging.getLogger("validate_corpus")


@dataclass
class Probleme:
    niveau: str        # "ERREUR" bloque la recette, "AVERT" est à examiner
    code: str          # identifiant stable, utile pour les tests et le suivi
    doc_id: str
    message: str


# --- Briques élémentaires ------------------------------------------------------
def sha256_fichier(chemin: Path) -> str:
    """Empreinte SHA-256 lue par blocs (un PDF de 50 Mo ne tient pas en mémoire)."""
    h = hashlib.sha256()
    with chemin.open("rb") as f:
        for bloc in iter(lambda: f.read(1024 * 1024), b""):
            h.update(bloc)
    return h.hexdigest()


def format_reel(chemin: Path) -> str | None:
    """Détecte le format par les premiers octets (« signature magique »)."""
    with chemin.open("rb") as f:
        debut = f.read(16)
    for signature, nom in SIGNATURES:
        if debut.startswith(signature):
            return nom
    return None


def resoudre_chemin(chemin_txt: str, racine: Path) -> tuple[Path | None, str | None]:
    """Retourne (chemin absolu sûr, None) ou (None, code d'erreur)."""
    if "\\" in chemin_txt:
        return None, "E_CHEMIN_BACKSLASH"          # le contrat impose la notation POSIX
    p = PurePosixPath(chemin_txt)
    if p.is_absolute() or PureWindowsPath(chemin_txt).drive:
        return None, "E_CHEMIN_ABSOLU"
    if ".." in p.parts:
        return None, "E_CHEMIN_SORTIE_RACINE"
    complet = (racine / p).resolve()
    if racine.resolve() not in complet.parents and complet != racine.resolve():
        return None, "E_CHEMIN_SORTIE_RACINE"
    return complet, None


def verifier_lisibilite(chemin: Path, fmt: str) -> str | None:
    """Retourne un message d'erreur, ou None si le fichier est lisible."""
    try:
        if fmt in ("jpg", "png"):
            from PIL import Image
            with Image.open(chemin) as im:
                im.verify()                          # détecte les fichiers corrompus
            with Image.open(chemin) as im:
                im.load()                            # décode tous les pixels : détecte les troncatures
                if im.width < 10 or im.height < 10:
                    return "image trop petite"
        elif fmt == "pdf":
            fin = chemin.read_bytes()[-2048:]
            if b"%%EOF" not in fin:
                return "PDF tronqué (marqueur %%EOF absent)"
            try:
                from pypdf import PdfReader
            except ImportError:
                return None                          # contrôle léger seulement
            lecteur = PdfReader(str(chemin))
            if lecteur.is_encrypted:
                return "PDF chiffré"
            if len(lecteur.pages) < 1:
                return "PDF sans page"
    except ImportError:
        return None
    except Exception as exc:                         # noqa: BLE001 : on journalise tout
        return f"{type(exc).__name__}: {exc}"
    return None


def lire_empreintes(chemin: Path) -> dict[str, str]:
    """Lit un fichier au format de `sha256sum` : « <hash>  <chemin> »."""
    table = {}
    for n, ligne in enumerate(chemin.read_text(encoding="utf-8").splitlines(), 1):
        if not ligne.strip():
            continue
        hash_, _, rel = ligne.partition("  ")
        if not SHA_RE.match(hash_) or not rel:
            raise ValueError(f"{chemin}, ligne {n} : format invalide")
        table[rel.strip().lstrip("*")] = hash_
    return table


def normaliser_doc(doc: dict) -> dict:
    """Ramène les noms de champs et valeurs au vocabulaire interne du script."""
    out = {ALIAS_CHAMPS.get(k, k): v for k, v in doc.items()}
    for champ, table in ALIAS_VALEURS.items():
        if out.get(champ) in table:
            out[champ] = table[out[champ]]
    return out


def charger_manifeste(chemin: Path) -> list[dict]:
    """Lit documents.json (liste ou enveloppe) ou un manifest.csv."""
    if chemin.suffix.lower() == ".csv":
        with chemin.open(newline="", encoding="utf-8-sig") as f:
            donnees = list(csv.DictReader(f))
    else:
        donnees = json.loads(chemin.read_text(encoding="utf-8"))
        if isinstance(donnees, dict):                # enveloppe {schema_version, documents}
            donnees = donnees.get("documents", donnees.get("items", []))
    if not isinstance(donnees, list):
        raise ValueError("le manifeste doit être une liste d'objets")
    return [normaliser_doc(d) for d in donnees]


# --- Validation d'un document ----------------------------------------------------
def valider_document(doc: dict, racine: Path, empreintes: dict[str, str],
                     problemes: list[Probleme]) -> dict | None:
    """Valide un document. Retourne {doc_id, chemin, sha256} si le fichier a été lu."""
    did = str(doc.get("doc_id", "<sans doc_id>"))

    def pb(niveau, code, msg):
        problemes.append(Probleme(niveau, code, did, msg))
        log.log(logging.ERROR if niveau == "ERREUR" else logging.WARNING,
                "[%s] %s : %s", code, did, msg)

    # 1. Champs et valeurs
    for champ in CHAMPS_OBLIGATOIRES:
        if doc.get(champ) in (None, ""):
            pb("ERREUR", "E_CHAMP_MANQUANT", f"champ obligatoire absent : {champ}")
    if doc.get("doc_id") and not DOC_ID_RE.match(did):
        pb("ERREUR", "E_DOC_ID_FORMAT", "doc_id ne respecte pas S00_M_2026_001")
    if doc.get("split") and doc["split"] not in SPLITS:
        pb("ERREUR", "E_SPLIT_INVALIDE", f"split « {doc['split']} » hors {sorted(SPLITS)}")
    if doc.get("type_reel") and doc["type_reel"] not in TYPES:
        pb("ERREUR", "E_TYPE_INVALIDE", f"type_reel « {doc['type_reel']} » hors {sorted(TYPES)}")
    if doc.get("origine") and doc["origine"] != "synthetique":
        pb("ERREUR", "E_ORIGINE_NON_SYNTHETIQUE",
           "origine ≠ synthetique : interdit au dépôt (règle P0)")
    if DOC_ID_CAHIER_RE.match(did) and doc.get("type_reel") in TYPES:
        lettre = "M" if doc["type_reel"] == "memoire" else "A"
        if did.split("_")[1] != lettre:
            pb("ERREUR", "E_DOC_ID_INCOHERENT", f"doc_id annonce {did.split('_')[1]} "
               f"mais type_reel = {doc['type_reel']}")
        if did.startswith("S99") != (doc.get("origine") == "synthetique"):
            pb("AVERT", "W_SOURCE_INCOHERENTE", "S99 est réservé aux sources synthétiques")

    etat = doc.get("etat_lecture")
    if etat and etat != "ok":
        pb("ERREUR", "E_ETAT_INVENTAIRE", f"l'inventaire a classé ce fichier « {etat} »")
    if doc.get("anomalie"):
        pb("AVERT", "W_ANOMALIE_INVENTAIRE", f"anomalie notée à l'inventaire : {doc['anomalie']}")

    # 2. Chemin
    if not doc.get("chemin"):
        return None
    complet, code = resoudre_chemin(str(doc["chemin"]), racine)
    if code:
        pb("ERREUR", code, f"chemin refusé : {doc['chemin']}")
        return None

    # 3. Fichier
    if not complet.is_file():
        pb("ERREUR", "E_FICHIER_ABSENT", f"introuvable : {doc['chemin']}")
        return None
    taille = complet.stat().st_size
    if taille == 0:
        pb("ERREUR", "E_FICHIER_VIDE", "fichier de 0 octet")
        return None
    if taille > MAX_OCTETS:
        pb("ERREUR", "E_TROP_GROS", f"{taille / 1024 / 1024:.1f} Mo > 50 Mo")
    fmt = format_reel(complet)
    if fmt is None:
        pb("ERREUR", "E_FORMAT_NON_AUTORISE", "signature ni PDF, ni JPEG, ni PNG")
        return None
    ext = EXTENSIONS.get(complet.suffix.lower())
    if ext != fmt:
        pb("AVERT", "W_EXTENSION_INCOHERENTE", f"extension {complet.suffix} mais contenu {fmt}")

    # 4. Lisibilité
    message = verifier_lisibilite(complet, fmt)
    if message:
        pb("ERREUR", "E_ILLISIBLE", message)

    # 5. Empreinte
    sha = sha256_fichier(complet)
    rel = PurePosixPath(doc["chemin"]).as_posix()
    attendus = {"manifeste": doc.get("sha256"), "MANIFEST.sha256": empreintes.get(rel)}
    for source, attendu in attendus.items():
        if attendu and attendu.lower() != sha:
            pb("ERREUR", "E_EMPREINTE_DIFFERENTE",
               f"SHA-256 ≠ {source} (fichier modifié ou corrompu)")
    if not any(attendus.values()):
        pb("AVERT", "W_EMPREINTE_ABSENTE", "aucune empreinte de référence pour ce fichier")
    return {"doc_id": did, "chemin": rel, "sha256": sha}


# --- Validation du corpus ----------------------------------------------------------
def valider_corpus(racine: Path, manifeste: Path, fichier_empreintes: Path | None):
    problemes: list[Probleme] = []
    docs = charger_manifeste(manifeste)
    empreintes = lire_empreintes(fichier_empreintes) if fichier_empreintes else {}
    log.info("Manifeste : %s (%d documents)", manifeste, len(docs))

    # garde-fou données personnelles : pas d'e-mail dans le manifeste
    for e in set(EMAIL_RE.findall(manifeste.read_text(encoding="utf-8"))):
        problemes.append(Probleme("ERREUR", "E_DONNEE_PERSONNELLE", "-",
                                  "adresse e-mail dans le manifeste"))
        log.error("[E_DONNEE_PERSONNELLE] adresse e-mail détectée dans le manifeste")

    vus: dict[str, int] = {}
    lus: list[dict] = []
    for doc in docs:
        did = str(doc.get("doc_id", ""))
        vus[did] = vus.get(did, 0) + 1
        if vus[did] == 2:
            problemes.append(Probleme("ERREUR", "E_DOC_ID_DOUBLON", did, "doc_id présent 2 fois"))
            log.error("[E_DOC_ID_DOUBLON] %s", did)
        lu = valider_document(doc, racine, empreintes, problemes)
        if lu:
            lus.append(lu)

    # doublons de contenu (même empreinte sous deux doc_id)
    par_sha: dict[str, list[str]] = {}
    for lu in lus:
        par_sha.setdefault(lu["sha256"], []).append(lu["doc_id"])
    for ids in par_sha.values():
        if len(ids) > 1:
            problemes.append(Probleme("AVERT", "W_DOUBLON_CONTENU", ids[0],
                                      f"contenu identique : {ids}"))
            log.warning("[W_DOUBLON_CONTENU] %s", ids)

    # fichiers présents sur disque mais absents du manifeste
    declares = {PurePosixPath(str(d.get("chemin", ""))).as_posix() for d in docs}
    for f in sorted(racine.rglob("*")):
        if f.is_file() and f.suffix.lower() in EXTENSIONS:
            rel = f.relative_to(racine).as_posix()
            if rel not in declares and "logs/" not in rel:
                problemes.append(Probleme("AVERT", "W_FICHIER_ORPHELIN", "-", f"non déclaré : {rel}"))
                log.warning("[W_FICHIER_ORPHELIN] %s", rel)
        elif f.is_file() and f.suffix.lower() not in EXTENSIONS_NEUTRES:
            rel = f.relative_to(racine).as_posix()
            if "logs/" not in rel:
                problemes.append(Probleme("AVERT", "W_FORMAT_IGNORE", "-",
                                          f"format hors périmètre (ni PDF, JPG, PNG) : {rel}"))
                log.warning("[W_FORMAT_IGNORE] %s", rel)

    # empreintes listées dans MANIFEST.sha256 pour un chemin que le manifeste ignore
    chemins_manifeste = {PurePosixPath(str(d.get("chemin", ""))).as_posix() for d in docs}
    for rel in empreintes:
        if rel not in chemins_manifeste:
            problemes.append(Probleme("AVERT", "W_EMPREINTE_ORPHELINE", "-",
                                      f"empreinte sans document dans le manifeste : {rel}"))
            log.warning("[W_EMPREINTE_ORPHELINE] %s", rel)
    return docs, lus, problemes


def ecrire_empreintes(lus: list[dict], sortie: Path) -> None:
    """Écrit MANIFEST.sha256 au format de `sha256sum` (vérifiable avec -c)."""
    lignes = [f"{lu['sha256']}  {lu['chemin']}" for lu in sorted(lus, key=lambda x: x["chemin"])]
    sortie.write_text("\n".join(lignes) + "\n", encoding="utf-8")
    log.info("Empreintes écrites : %s (%d fichiers)", sortie, len(lignes))


# --- Programme principal --------------------------------------------------------
def configurer_journal(dossier: Path, horodatage: str) -> Path:
    dossier.mkdir(parents=True, exist_ok=True)
    fichier = dossier / f"validation_{horodatage}.log"
    log.setLevel(logging.INFO)
    log.handlers.clear()
    fmt = logging.Formatter("%(asctime)s | %(levelname)-7s | %(message)s")
    for h in (logging.FileHandler(fichier, encoding="utf-8"), logging.StreamHandler()):
        h.setFormatter(fmt)
        log.addHandler(h)
    return fichier


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Validation automatique du corpus MNEMIA")
    ap.add_argument("--racine", type=Path, required=True, help="dossier racine des données")
    ap.add_argument("--manifeste", type=Path, required=True, help="documents.json")
    ap.add_argument("--empreintes", type=Path, help="MANIFEST.sha256 à vérifier")
    ap.add_argument("--ecrire-empreintes", type=Path, help="écrire MANIFEST.sha256 ici")
    ap.add_argument("--logs", type=Path, default=Path("logs"), help="dossier du journal")
    ap.add_argument("--phase", choices=["inventaire", "complet"], default="complet",
                    help="inventaire : seuls doc_id et chemin sont exigés ; complet : tous les champs")
    ap.add_argument("--doc-id-regex", help="regex du doc_id (défaut : format du cahier S99_M_2026_001)")
    args = ap.parse_args(argv)
    global DOC_ID_RE, CHAMPS_OBLIGATOIRES
    DOC_ID_RE = re.compile(args.doc_id_regex) if args.doc_id_regex else DOC_ID_CAHIER_RE
    CHAMPS_OBLIGATOIRES = CHAMPS_INVENTAIRE if args.phase == "inventaire" else CHAMPS_COMPLETS

    horodatage = datetime.now().strftime("%Y%m%d_%H%M%S")
    fichier_log = configurer_journal(args.logs, horodatage)
    debut = time.perf_counter()
    log.info("validate_corpus v%s | python %s", VERSION_SCRIPT, sys.version.split()[0])
    try:
        docs, lus, problemes = valider_corpus(args.racine, args.manifeste, args.empreintes)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        log.error("Impossible de valider : %s", exc)
        return 2

    if args.ecrire_empreintes:
        ecrire_empreintes(lus, args.ecrire_empreintes)

    erreurs = [p for p in problemes if p.niveau == "ERREUR"]
    avert = [p for p in problemes if p.niveau == "AVERT"]
    duree = round(time.perf_counter() - debut, 2)
    rapport = {
        "script_version": VERSION_SCRIPT, "date": datetime.now().astimezone().isoformat(),
        "racine": Path(args.racine).name, "manifeste": Path(args.manifeste).name,
        "sha256_manifeste": sha256_fichier(args.manifeste),
        "documents_declares": len(docs), "documents_lus": len(lus),
        "erreurs": len(erreurs), "avertissements": len(avert), "duree_s": duree,
        "verdict": "VALIDE" if not erreurs else "REFUSE",
        "problemes": [asdict(p) for p in problemes],
    }
    fichier_json = args.logs / f"validation_{horodatage}.json"
    fichier_json.write_text(json.dumps(rapport, ensure_ascii=False, indent=2), encoding="utf-8")
    log.info("Bilan : %d documents | %d erreur(s) | %d avertissement(s) | %.2f s",
             len(docs), len(erreurs), len(avert), duree)
    log.info("VERDICT : %s | journal : %s | rapport : %s", rapport["verdict"],
             fichier_log, fichier_json)
    return 0 if not erreurs else 1


if __name__ == "__main__":
    sys.exit(main())
