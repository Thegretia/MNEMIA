"""MNEMIA - génération reproductible des splits et scellement du test (tâche J1 de DASSI Riostelle).

Outil autonome de découpage d'un corpus complet en entraînement, validation et test scellé, par groupes
de documents apparentés. Il sert à découper un NOUVEAU corpus (corpus réel, corpus synthétique
régénéré). Le corpus synthétique de la version v0.5.0 a été découpé par ``sous_axe_1_1_corpus/decoupage.py``,
dont ce script reprend les entrées, les identifiants et le format de scellement.

Entrées (normalisées le 18/12 sur la chaîne de l'axe 1) :
- ``documents.json`` au contrat de l'axe (``{"version_contrat", "documents": [...]}``, identifiants
  ``MNM-XXXXXX``, champ ``groupe``) ; l'ancienne liste ``[{doc_id, label, group_id, files}]`` reste
  acceptée, avec des identifiants ``MNM-XXXXXX`` ;
- la racine des chemins : ``MNEMIA_AXE1_DONNEES`` par défaut ;
- les proportions de ``configs/axe1.yaml`` (section ``decoupage`` : ``proportion_test_scelle``,
  ``proportion_validation``) et la graine globale, sauf ``--part-test``, ``--part-validation``, ``--graine``.

Sorties, dans un dossier PRIVÉ (refusé s'il est dans le dépôt Git) :
- ``entrainement.txt``, ``validation.txt``, ``test.txt`` (un identifiant par ligne) ;
- ``splits.json`` : graine, proportions, effectifs, listes ;
- ``test_scelle.tar`` : archive tar déterministe (PAX, dates à zéro, ordre trié) contenant
  ``manifest/documents.json`` du test et ses fichiers, comme ``decoupage.sceller`` ;
- ``test_scelle.sha256`` : empreinte au format ``sha256sum`` ;
- ``audit_splits.json`` : effectifs par classe et par groupe, contrôles, empreinte ; aucun identifiant.

Usage, depuis ``ai-service/axe1`` :
    python -m sous_axe_1_1_corpus.splits_dassi.generer_splits_mnemia --manifest <documents.json> --out <dossier privé>
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
import tarfile
from collections import Counter
from pathlib import Path, PurePosixPath
from typing import Any

from sklearn.model_selection import StratifiedGroupKFold

from commun.config import RACINE_DEPOT, charger_configuration
from commun.corpus import MOTIF_DOC_ID

SPLITS = ("entrainement", "validation", "test")
LABELS = ("memoire", "autre")
NOM_ARCHIVE = "test_scelle.tar"
GROUPES_MIN_PAR_CLASSE = 8


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def load_manifest(path: Path) -> list[dict[str, Any]]:
    """Liste des documents, au format du contrat (``documents``) ou à l'ancien format (liste)."""
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict):
        data = data.get("documents")
    if not isinstance(data, list) or not data:
        raise ValueError("Le manifeste doit être une liste non vide ou contenir la clé 'documents'.")
    return data


def fichiers_du_document(rec: dict[str, Any]) -> list[str]:
    """Fichiers rattachés : ``files`` (ancien format) ou ``fichier`` + images de ``pages`` (contrat)."""
    if "files" in rec:
        files = rec["files"]
        return [files] if isinstance(files, str) else list(files)
    fichiers = [rec["fichier"]] if rec.get("fichier") else []
    fichiers += [p["image"] for p in rec.get("pages", []) if p.get("image")]
    return fichiers


def validate_records(records: list[dict[str, Any]], root: Path) -> list[dict[str, Any]]:
    seen_ids: set[str] = set()
    rows = []
    hash_owner: dict[str, tuple[str, str]] = {}
    for i, rec in enumerate(records):
        for key in ("doc_id", "label"):
            if key not in rec:
                raise ValueError(f"Enregistrement {i}: champ obligatoire absent: {key}")
        doc_id = str(rec["doc_id"]).strip()
        label = str(rec["label"]).strip()
        group_id = str(rec.get("groupe") or rec.get("group_id") or doc_id).strip()
        if not MOTIF_DOC_ID.match(doc_id):
            raise ValueError(f"Enregistrement {i}: identifiant hors contrat {doc_id!r} (attendu MNM-XXXXXX)")
        if label not in LABELS:
            raise ValueError(f"{doc_id}: label {label!r} hors {LABELS}")
        if doc_id in seen_ids:
            raise ValueError(f"doc_id dupliqué dans le manifeste: {doc_id}")
        seen_ids.add(doc_id)
        files = fichiers_du_document(rec)
        if not files:
            raise ValueError(f"{doc_id}: aucun fichier rattaché.")
        checked_files = []
        for rel in files:
            # Les chemins absolus et les chemins remontant au-dessus de la racine sont interdits.
            posix = PurePosixPath(str(rel).replace("\\", "/"))
            if posix.is_absolute() or ".." in posix.parts:
                raise ValueError(f"Chemin non sûr pour {doc_id}: {rel}")
            p = (root / Path(*posix.parts)).resolve()
            if not p.is_file():
                raise FileNotFoundError(f"Fichier absent pour {doc_id}: {p}")
            digest = sha256_file(p)
            precedent = hash_owner.get(digest)
            # Copie exacte entre deux documents : admise dans un même groupe (doublon injecté et regroupé),
            # refusée entre groupes différents (fuite certaine si les groupes tombent dans deux parties).
            if precedent is not None and precedent[0] != doc_id and precedent[1] != group_id:
                raise ValueError(
                    f"Doublon exact entre {precedent[0]} et {doc_id} (groupes différents, SHA-256 {digest[:16]}...) : "
                    "les regrouper avant le découpage."
                )
            hash_owner.setdefault(digest, (doc_id, group_id))
            checked_files.append((str(posix), p, digest))
        rows.append({"doc_id": doc_id, "label": label, "group_id": group_id, "record": rec, "files": checked_files})
    return rows


def choose_fold(y: list[str], groups: list[str], n_splits: int, target_fraction: float, seed: int):
    splitter = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    best = None
    for keep_idx, hold_idx in splitter.split([0] * len(y), y, groups):
        # Priorité à la proximité de la taille cible ; la stratification est assurée par StratifiedGroupKFold.
        score = abs(len(hold_idx) / len(y) - target_fraction)
        if best is None or score < best[0]:
            best = (score, set(keep_idx), set(hold_idx))
    if best is None:
        raise RuntimeError("Impossible de construire les folds.")
    return best[1], best[2]


def nombre_de_plis(fraction: float) -> int:
    """Nombre de plis dont un pli vaut environ ``fraction`` (0,15 -> 7 ; 0,2 -> 5)."""
    return max(2, round(1 / fraction))


def decouper(rows: list[dict[str, Any]], part_test: float, part_validation: float, graine: int) -> dict[str, list[str]]:
    """Test = ``part_test`` du total ; validation = ``part_validation`` du reste (le développement)."""
    labels = [r["label"] for r in rows]
    groups = [r["group_id"] for r in rows]
    if set(labels) != set(LABELS):
        raise ValueError("Le corpus doit contenir les deux classes attendues : memoire et autre.")
    groupes_par_classe = {lab: len({r["group_id"] for r in rows if r["label"] == lab}) for lab in LABELS}
    if min(groupes_par_classe.values()) < GROUPES_MIN_PAR_CLASSE:
        raise ValueError(
            "Pas assez de groupes indépendants par classe pour une stratification robuste "
            f"(minimum : {GROUPES_MIN_PAR_CLASSE}). Groupes par classe : {groupes_par_classe}."
        )
    dev_idx, test_idx = choose_fold(labels, groups, nombre_de_plis(part_test), part_test, graine)
    dev = sorted(dev_idx)
    train_local, val_local = choose_fold(
        [labels[i] for i in dev], [groups[i] for i in dev], nombre_de_plis(part_validation), part_validation, graine + 1
    )
    parties = {
        "entrainement": sorted(rows[dev[i]]["doc_id"] for i in train_local),
        "validation": sorted(rows[dev[i]]["doc_id"] for i in val_local),
        "test": sorted(rows[i]["doc_id"] for i in test_idx),
    }
    verifier_partition(rows, parties)
    return parties


def verifier_partition(rows: list[dict[str, Any]], parties: dict[str, list[str]]) -> None:
    """Partition complète, disjointe, sans groupe partagé entre deux parties."""
    sets = {k: set(v) for k, v in parties.items()}
    for a in SPLITS:
        for b in SPLITS:
            if a < b and sets[a] & sets[b]:
                raise RuntimeError(f"Fuite détectée : doc_id présent dans {a} et {b}.")
    if set.union(*sets.values()) != {r["doc_id"] for r in rows}:
        raise RuntimeError("La partition ne couvre pas exactement le manifeste.")
    groupe = {r["doc_id"]: r["group_id"] for r in rows}
    groupes = {k: {groupe[i] for i in v} for k, v in sets.items()}
    for a in SPLITS:
        for b in SPLITS:
            if a < b and groupes[a] & groupes[b]:
                raise RuntimeError(f"Fuite détectée : un groupe apparaît dans {a} et {b}.")


def _ajouter(archive: tarfile.TarFile, nom: str, contenu: bytes) -> None:
    """Membre déterministe (dates et propriétaires à zéro), comme ``decoupage._ajouter``."""
    info = tarfile.TarInfo(nom)
    info.size = len(contenu)
    info.mtime = 0
    info.uid = info.gid = 0
    info.uname = info.gname = ""
    archive.addfile(info, io.BytesIO(contenu))


def sceller(rows: list[dict[str, Any]], test_ids: set[str], chemin: Path) -> str:
    """Archive tar déterministe du test (manifeste au contrat + fichiers), renvoie son SHA-256."""
    test_rows = [r for r in rows if r["doc_id"] in test_ids]
    manifeste = {"documents": [r["record"] for r in test_rows]}
    fichiers = sorted({(rel, str(chemin_abs)) for r in test_rows for rel, chemin_abs, _ in r["files"]})
    with tarfile.open(chemin, "w", format=tarfile.PAX_FORMAT) as archive:
        _ajouter(archive, "manifest/documents.json", json.dumps(manifeste, ensure_ascii=False, indent=2).encode())
        for relatif, absolu in fichiers:
            _ajouter(archive, relatif, Path(absolu).read_bytes())
    return sha256_file(chemin)


def hors_du_depot(out: Path) -> None:
    """Les listes du test et l'archive ne doivent jamais être écrites dans le dépôt Git."""
    try:
        out.resolve().relative_to(RACINE_DEPOT.resolve())
    except ValueError:
        return
    raise ValueError(f"dossier de sortie dans le dépôt Git ({out}) : choisir un dossier privé")


def generer(manifest: Path, root: Path, out: Path, part_test: float, part_validation: float, graine: int) -> dict[str, Any]:
    hors_du_depot(out)
    out.mkdir(parents=True, exist_ok=True)
    rows = validate_records(load_manifest(manifest), root)
    parties = decouper(rows, part_test, part_validation, graine)
    for nom, ids in parties.items():
        (out / f"{nom}.txt").write_text("\n".join(ids) + "\n", encoding="utf-8")
    (out / "splits.json").write_text(
        json.dumps(
            {
                "graine": graine,
                "proportions": {"test": part_test, "validation": part_validation},
                "effectifs": {k: len(v) for k, v in parties.items()},
                "parties": parties,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    empreinte = sceller(rows, set(parties["test"]), out / NOM_ARCHIVE)
    (out / "test_scelle.sha256").write_text(f"{empreinte}  {NOM_ARCHIVE}\n", encoding="utf-8")
    sets = {k: set(v) for k, v in parties.items()}
    audit = {
        "graine": graine,
        "proportions_cibles": {"test": part_test, "validation_du_developpement": part_validation},
        "effectifs": {k: len(v) for k, v in parties.items()},
        "classes": {k: dict(sorted(Counter(r["label"] for r in rows if r["doc_id"] in ids).items())) for k, ids in sets.items()},
        "groupes": {k: len({r["group_id"] for r in rows if r["doc_id"] in ids}) for k, ids in sets.items()},
        "recouvrement_documents": False,
        "recouvrement_groupes": False,
        "archive_test": NOM_ARCHIVE,
        "sha256_archive_test": empreinte,
        "avertissement": "Archive non chiffrée : le scellement repose sur le stockage privé et l'interdiction "
        "d'ouverture avant la recette autorisée.",
    }
    (out / "audit_splits.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
    return audit


def main(argv: list[str] | None = None) -> int:
    config = charger_configuration()
    section = config.section("decoupage")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True, help="documents.json au contrat (ou ancienne liste)")
    ap.add_argument("--root", type=Path, default=config.racine_donnees, help="racine des chemins (défaut : MNEMIA_AXE1_DONNEES)")
    ap.add_argument("--out", type=Path, required=True, help="dossier privé, hors du dépôt")
    ap.add_argument("--part-test", type=float, default=float(section["proportion_test_scelle"]))
    ap.add_argument("--part-validation", type=float, default=float(section["proportion_validation"]))
    ap.add_argument("--graine", type=int, default=int(config.section("projet")["graine_globale"]))
    a = ap.parse_args(argv)
    try:
        audit = generer(a.manifest, a.root, a.out, a.part_test, a.part_validation, a.graine)
    except (ValueError, FileNotFoundError, RuntimeError) as exc:
        print(f"ERREUR : {exc}", file=sys.stderr)
        return 1
    print("Splits générés et contrôlés.")
    print("Documents :", audit["effectifs"])
    print("Groupes   :", audit["groupes"])
    print("SHA-256 test :", audit["sha256_archive_test"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
