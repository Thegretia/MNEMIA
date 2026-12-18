#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MNEMIA - génération reproductible des splits et scellement du test.

Entrée attendue : manifest/documents.json
Format : liste d'objets contenant au minimum :
{
  "doc_id": "DOC_0001",
  "label": "memoire",                 # ou "autre"
  "group_id": "FAMILLE_001",          # même groupe pour les documents liés
  "files": ["pdf/DOC_0001.pdf", "pages/DOC_0001/page_001.png"]
}

Exécution :
python generer_splits_mnemia.py --manifest manifest/documents.json --root . --out artefacts_splits

Dépendance :
python -m pip install scikit-learn
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

from sklearn.model_selection import StratifiedGroupKFold


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def load_manifest(path: Path):
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict):
        data = data.get("documents")
    if not isinstance(data, list) or not data:
        raise ValueError("Le manifeste doit être une liste non vide ou contenir la clé 'documents'.")
    return data


def validate_records(records, root: Path):
    seen_ids = set()
    rows = []
    hash_owner = {}
    for i, rec in enumerate(records):
        for key in ("doc_id", "label", "files"):
            if key not in rec:
                raise ValueError(f"Enregistrement {i}: champ obligatoire absent: {key}")
        doc_id = str(rec["doc_id"]).strip()
        label = str(rec["label"]).strip()
        group_id = str(rec.get("group_id") or doc_id).strip()
        if not doc_id or not label or not group_id:
            raise ValueError(f"Enregistrement {i}: doc_id, label et group_id ne peuvent pas être vides.")
        if doc_id in seen_ids:
            raise ValueError(f"doc_id dupliqué dans le manifeste: {doc_id}")
        seen_ids.add(doc_id)
        files = rec["files"]
        if isinstance(files, str):
            files = [files]
        if not isinstance(files, list) or not files:
            raise ValueError(f"{doc_id}: 'files' doit être une liste non vide.")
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
            previous = hash_owner.get(digest)
            if previous is not None and previous != doc_id:
                raise ValueError(
                    f"Doublon exact détecté entre {previous} et {doc_id} "
                    f"(SHA-256 {digest[:16]}...). Corriger/regrouper avant le split."
                )
            hash_owner[digest] = doc_id
            checked_files.append((str(posix), p, digest))
        rows.append({
            "doc_id": doc_id, "label": label, "group_id": group_id,
            "files": checked_files
        })
    return rows


def choose_fold(y, groups, n_splits: int, target_fraction: float, seed: int):
    splitter = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    best = None
    all_idx = set(range(len(y)))
    for keep_idx, hold_idx in splitter.split([0] * len(y), y, groups):
        fraction = len(hold_idx) / len(y)
        # Priorité à la proximité de la taille cible; la stratification est assurée
        # par StratifiedGroupKFold, sous réserve d'un nombre suffisant de groupes.
        score = abs(fraction - target_fraction)
        if best is None or score < best[0]:
            best = (score, set(keep_idx), set(hold_idx))
    if best is None:
        raise RuntimeError("Impossible de construire les folds.")
    return best[1], best[2]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default="manifest/documents.json")
    ap.add_argument("--root", default=".")
    ap.add_argument("--out", default="artefacts_splits")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    root = Path(args.root).resolve()
    manifest_path = (root / args.manifest).resolve()
    out = (root / args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)

    records = load_manifest(manifest_path)
    rows = validate_records(records, root)

    labels = [r["label"] for r in rows]
    groups = [r["group_id"] for r in rows]
    if len(set(labels)) < 2:
        raise ValueError("Le corpus doit contenir les deux classes attendues : mémoire et autre.")
    groups_per_class = {
        lab: len({r["group_id"] for r in rows if r["label"] == lab})
        for lab in sorted(set(labels))
    }
    if min(groups_per_class.values()) < 8:
        raise ValueError(
            "Pas assez de groupes indépendants par classe pour une stratification "
            "train/validation/test robuste (minimum conseillé : 8 par classe). "
            f"Groupes par classe : {groups_per_class}. Ne pas remplacer les groupes par des pages."
        )

    # 20 % test scellé, puis 12,5 % du reliquat en validation (= environ 10 % du total).
    trainval_idx, test_idx = choose_fold(labels, groups, 5, 0.20, args.seed)
    trainval_rows = [rows[i] for i in sorted(trainval_idx)]
    y_tv = [r["label"] for r in trainval_rows]
    g_tv = [r["group_id"] for r in trainval_rows]
    train_local, val_local = choose_fold(y_tv, g_tv, 8, 0.125, args.seed + 1)
    tv_indices = sorted(trainval_idx)
    train_idx = {tv_indices[i] for i in train_local}
    val_idx = {tv_indices[i] for i in val_local}

    splits = {
        "train": [rows[i]["doc_id"] for i in sorted(train_idx)],
        "validation": [rows[i]["doc_id"] for i in sorted(val_idx)],
        "test": [rows[i]["doc_id"] for i in sorted(test_idx)],
    }
    # Vérification stricte : partition complète, disjointe, sans groupe partagé.
    sets = {k: set(v) for k, v in splits.items()}
    if sets["train"] & sets["validation"] or sets["train"] & sets["test"] or sets["validation"] & sets["test"]:
        raise RuntimeError("Fuite détectée : doc_id présent dans plusieurs splits.")
    if set.union(*sets.values()) != {r["doc_id"] for r in rows}:
        raise RuntimeError("La partition ne couvre pas exactement le manifeste.")
    group_sets = {
        name: {r["group_id"] for r in rows if r["doc_id"] in ids}
        for name, ids in sets.items()
    }
    if (group_sets["train"] & group_sets["validation"] or
        group_sets["train"] & group_sets["test"] or
        group_sets["validation"] & group_sets["test"]):
        raise RuntimeError("Fuite détectée : une famille/groupe apparaît dans plusieurs splits.")

    # Fichiers de split lisibles par les pipelines.
    (out / "train.txt").write_text("\n".join(splits["train"]) + "\n", encoding="utf-8")
    (out / "validation.txt").write_text("\n".join(splits["validation"]) + "\n", encoding="utf-8")
    (out / "test.txt").write_text("\n".join(splits["test"]) + "\n", encoding="utf-8")
    split_payload = {
        "project": "MNEMIA - Axe 1 / sous-axe 1.1",
        "seed": args.seed,
        "ratios_cibles": {"train": 0.70, "validation": 0.10, "test": 0.20},
        "counts": {k: len(v) for k, v in splits.items()},
        "splits": splits,
    }
    (out / "splits.json").write_text(
        json.dumps(split_payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # Archive de test : conservée hors du dépôt Git et remise au responsable autorisé.
    test_ids = sets["test"]
    test_records = [r for r in rows if r["doc_id"] in test_ids]
    archive_path = out / "TEST_SCELLE.zip"
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        archive_manifest = []
        for r in test_records:
            item = {"doc_id": r["doc_id"], "label": r["label"], "group_id": r["group_id"], "files": []}
            for rel, abs_path, digest in r["files"]:
                zf.write(abs_path, arcname=f"corpus/{rel}")
                item["files"].append({"path": f"corpus/{rel}", "sha256": digest})
            archive_manifest.append(item)
        zf.writestr(
            "test_manifest.json",
            json.dumps(archive_manifest, ensure_ascii=False, indent=2)
        )

    audit = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "manifest": str(manifest_path.relative_to(root)),
        "seed": args.seed,
        "document_counts": {k: len(v) for k, v in splits.items()},
        "class_counts": {
            name: dict(Counter(r["label"] for r in rows if r["doc_id"] in ids))
            for name, ids in sets.items()
        },
        "group_counts": {name: len(gs) for name, gs in group_sets.items()},
        "group_overlap": False,
        "document_overlap": False,
        "duplicate_file_hashes_across_documents": 0,
        "test_archive": archive_path.name,
        "test_archive_sha256": sha256_file(archive_path),
        "warning": (
            "ZIP non chiffré : le scellement repose sur le contrôle d'accès, "
            "le stockage hors dépôt et l'interdiction d'ouverture avant la recette."
        ),
    }
    (out / "audit_splits.json").write_text(
        json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # Sommes de contrôle pour vérifier l'intégrité après transfert.
    hash_lines = []
    for p in sorted(out.iterdir()):
        if p.is_file() and p.name != "SHA256SUMS.txt":
            hash_lines.append(f"{sha256_file(p)}  {p.name}")
    (out / "SHA256SUMS.txt").write_text("\n".join(hash_lines) + "\n", encoding="utf-8")

    print("Splits générés et contrôlés.")
    print("Documents :", audit["document_counts"])
    print("Groupes   :", audit["group_counts"])
    print("SHA-256 test :", audit["test_archive_sha256"])
    print("Sortie :", out)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERREUR : {exc}", file=sys.stderr)
        sys.exit(1)
