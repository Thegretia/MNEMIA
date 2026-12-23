import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

# Classes attendues pour la classification du corpus v1
ALLOWED_DOC_CLASSES = {"memoire", "autre"}

# Quatre zones obligatoires et leur convention unique : [xc, yc, w, h] normalisée
REQUIRED_ZONES = {"theme", "auteurs", "encadrants", "annee"}
ALLOWED_ZONE_LABELS = REQUIRED_ZONES

# Champs attendus dans `fields`
EXPECTED_FIELDS = {"theme", "auteurs", "encadrants", "annee", "resume"}

# Splits attendus
EXPECTED_SPLITS = {"train", "validation", "test"}


def _is_valid_norm_bbox(bbox: Any) -> bool:
    """
    Vérifie la convention unique bbox = [xc, yc, w, h] normalisée dans [0.0, 1.0],
    avec largeur et hauteur strictement positives.
    """
    if not isinstance(bbox, list) or len(bbox) != 4:
        return False
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in bbox):
        return False
    xc, yc, w, h = [float(v) for v in bbox]
    if any(not (0.0 <= val <= 1.0) for val in (xc, yc, w, h)):
        return False
    if w <= 0.0 or h <= 0.0:
        return False
    return True


def _extract_doc_id(entry: dict[str, Any]) -> str | None:
    """Récupère l'identifiant stable d'un document."""
    doc_id = entry.get("document_id")
    if isinstance(doc_id, str) and doc_id.strip():
        return doc_id.strip()
    return None


def _extract_doc_class(entry: dict[str, Any]) -> str | None:
    """
    Extrait la classe du document ('memoire' ou 'autre') depuis les champs
    courants (`label`, `document_type`, ou `classification.decision`).
    """
    for key in ("label", "document_type", "class"):
        val = entry.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    classification = entry.get("classification")
    if isinstance(classification, dict):
        dec = classification.get("decision")
        if isinstance(dec, str) and dec.strip():
            return dec.strip()
    return None


def _extract_split(entry: dict[str, Any]) -> str | None:
    """Récupère le split ('train', 'validation', 'test') si présent sur l'entrée."""
    val = entry.get("split")
    if isinstance(val, str) and val.strip():
        return val.strip()
    return None


def _extract_pdf_kind(entry: dict[str, Any]) -> str:
    """
    Identifie le type de PDF si renseigné (ex: 'digital', 'scan', 'synthetic_scan'),
    sinon retourne 'non_specifie'.
    """
    for key in ("pdf_type", "modality", "render_mode", "format_kind"):
        val = entry.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    meta = entry.get("metadata")
    if isinstance(meta, dict):
        for key in ("pdf_type", "modality", "render_mode"):
            val = meta.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
    return "non_specifie"


def _load_split_ids(splits_dir: Path) -> dict[str, list[str]]:
    """
    Charge les identifiants par split depuis des fichiers `train.txt`/`train.json`,
    `validation.txt`/`val.json`, `test.txt`/`test.json` si présents.
    """
    split_map: dict[str, list[str]] = {}
    if not splits_dir.exists() or not splits_dir.is_dir():
        return split_map

    aliases = {
        "train": ["train.txt", "train.json", "train.ids"],
        "validation": ["validation.txt", "val.txt", "validation.json", "val.json"],
        "test": ["test.txt", "test.json", "test_sealed.txt", "test_sealed.json"],
    }

    for split_name, candidates in aliases.items():
        for fname in candidates:
            fpath = splits_dir / fname
            if fpath.exists():
                ids: list[str] = []
                if fpath.suffix == ".json":
                    data = json.loads(fpath.read_text(encoding="utf-8"))
                    if isinstance(data, list):
                        ids = [str(x).strip() for x in data if str(x).strip()]
                    elif isinstance(data, dict) and "document_ids" in data:
                        ids = [str(x).strip() for x in data["document_ids"]]
                else:
                    lines = fpath.read_text(encoding="utf-8").splitlines()
                    ids = [line.strip() for line in lines if line.strip()]
                split_map[split_name] = ids
                break

    return split_map


def _normalize_items(raw_data: Any, list_key: str) -> list[dict[str, Any]]:
    """Accepte soit une liste directe d'objets, soit un dict contenant `list_key`."""
    if isinstance(raw_data, list):
        return [x for x in raw_data if isinstance(x, dict)]
    if isinstance(raw_data, dict):
        if list_key in raw_data and isinstance(raw_data[list_key], list):
            return [x for x in raw_data[list_key] if isinstance(x, dict)]
        if "documents" in raw_data and isinstance(raw_data["documents"], list):
            return [x for x in raw_data["documents"] if isinstance(x, dict)]
    return []


def verify_corpus_labels(
    manifest_path: str | Path = "manifest/documents.json",
    annotations_path: str | Path = "annotations.json",
    splits_dir: str | Path = "splits",
    transcriptions_dir: str | Path | None = "transcriptions",
    report_json_path: str | Path = "rapport_coherence_labels.json",
    report_txt_path: str | Path = "rapport_coherence_labels.txt",
) -> dict[str, Any]:
    """
    Exécute l'audit complet de cohérence des labels, de présence des classes,
    d'équilibre et d'absence de fuite entre splits pour le corpus synthétique v1.
    """
    manifest_file = Path(manifest_path)
    annotations_file = Path(annotations_path)
    splits_path = Path(splits_dir)
    trans_path = Path(transcriptions_dir) if transcriptions_dir else None

    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []

    def add_error(code: str, message: str, doc_id: str | None = None) -> None:
        errors.append({"code": code, "document_id": doc_id, "message": message})

    def add_warning(code: str, message: str, doc_id: str | None = None) -> None:
        warnings.append({"code": code, "document_id": doc_id, "message": message})

    # 1. Chargement du manifeste et des annotations
    if not manifest_file.exists():
        add_error("MISSING_MANIFEST", f"Fichier manifeste introuvable : {manifest_file}")
        manifest_docs = []
    else:
        raw_manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
        manifest_docs = _normalize_items(raw_manifest, "documents")

    if not annotations_file.exists():
        add_error(
            "MISSING_ANNOTATIONS",
            f"Fichier d'annotations introuvable : {annotations_file}",
        )
        annotations_items = []
    else:
        raw_annotations = json.loads(annotations_file.read_text(encoding="utf-8"))
        annotations_items = _normalize_items(raw_annotations, "annotations")

    # 2. Indexation et vérification des identifiants + source_kind explicite
    manifest_by_id: dict[str, dict[str, Any]] = {}
    doc_to_split: dict[str, str] = {}
    group_to_ids: dict[str, list[str]] = defaultdict(list)

    for idx, doc in enumerate(manifest_docs):
        doc_id = _extract_doc_id(doc)
        if not doc_id:
            add_error(
                "MISSING_DOC_ID",
                f"Document à l'index {idx} sans `document_id` valide.",
            )
            continue

        if doc_id in manifest_by_id:
            add_error(
                "DUPLICATE_MANIFEST_ID",
                f"`document_id` dupliqué dans le manifeste : {doc_id}",
                doc_id=doc_id,
            )
            continue

        manifest_by_id[doc_id] = doc

        # Règle : corpus explicitement synthétique, aucun mélange silencieux
        source_kind = doc.get("source_kind")
        if source_kind != "synthetic":
            add_error(
                "INVALID_SOURCE_KIND",
                f"`source_kind` doit valoir 'synthetic' (reçu: {source_kind!r}).",
                doc_id=doc_id,
            )

        # Détection éventuelle d'un groupe parent pour éviter les fuites de variantes
        for grp_key in ("source_doc_id", "base_id", "group_id", "template_id"):
            grp_val = doc.get(grp_key)
            if isinstance(grp_val, str) and grp_val.strip():
                group_to_ids[grp_val.strip()].append(doc_id)
                break

        sp = _extract_split(doc)
        if sp:
            if sp not in EXPECTED_SPLITS:
                add_warning("UNKNOWN_SPLIT", f"Split non standard : {sp!r}", doc_id=doc_id)
            doc_to_split[doc_id] = sp

    # 3. Chargement des splits externes si présents et vérification des fuites
    loaded_splits = _load_split_ids(splits_path)
    for sp_name, ids in loaded_splits.items():
        seen_in_split: set[str] = set()
        for did in ids:
            if did in seen_in_split:
                add_error(
                    "DUPLICATE_IN_SPLIT",
                    f"Identifiant {did} présent plusieurs fois dans le split '{sp_name}'.",
                    doc_id=did,
                )
            seen_in_split.add(did)

            if did in doc_to_split and doc_to_split[did] != sp_name:
                add_error(
                    "SPLIT_MISMATCH",
                    f"Split incohérent pour {did}: manifeste='{doc_to_split[did]}', fichier split='{sp_name}'.",
                    doc_id=did,
                )
            doc_to_split[did] = sp_name

            if did not in manifest_by_id:
                add_error(
                    "ORPHAN_SPLIT_ID",
                    f"Identifiant {did} dans le split '{sp_name}' absent du manifeste.",
                    doc_id=did,
                )

    # Vérification de chevauchement entre paires de splits
    split_sets: dict[str, set[str]] = defaultdict(set)
    for did, sp_name in doc_to_split.items():
        split_sets[sp_name].add(did)

    split_names = sorted(split_sets.keys())
    for i in range(len(split_names)):
        for j in range(i + 1, len(split_names)):
            s1, s2 = split_names[i], split_names[j]
            overlap = sorted(split_sets[s1].intersection(split_sets[s2]))
            if overlap:
                add_error(
                    "DATA_LEAKAGE_ACROSS_SPLITS",
                    f"Fuite détectée entre '{s1}' et '{s2}' : {len(overlap)} identifiant(s) commun(s) -> {overlap[:10]}",
                )

    # Vérification de fuite par groupe source si des variantes (numérique/scan) existent
    for grp_id, member_ids in group_to_ids.items():
        member_splits = {doc_to_split[m] for m in member_ids if m in doc_to_split}
        if len(member_splits) > 1:
            add_error(
                "GROUP_LEAKAGE_ACROSS_SPLITS",
                f"Le groupe '{grp_id}' ({member_ids}) est réparti sur plusieurs splits : {sorted(member_splits)}",
            )

    # 4. Vérification des annotations, classes, 4 zones et champs
    annotations_by_id: dict[str, dict[str, Any]] = {}
    class_counts: Counter[str] = Counter()
    split_class_counts: dict[str, Counter[str]] = defaultdict(Counter)
    pdf_kind_counts: Counter[str] = Counter()
    zone_label_counts: Counter[str] = Counter()

    for idx, ann in enumerate(annotations_items):
        doc_id = _extract_doc_id(ann)
        if not doc_id:
            add_error(
                "MISSING_ANNOTATION_DOC_ID",
                f"Annotation à l'index {idx} sans `document_id` valide.",
            )
            continue

        if doc_id in annotations_by_id:
            add_error(
                "DUPLICATE_ANNOTATION_ID",
                f"`document_id` dupliqué dans les annotations : {doc_id}",
                doc_id=doc_id,
            )
            continue

        annotations_by_id[doc_id] = ann

        if doc_id not in manifest_by_id:
            add_error(
                "UNMATCHED_ANNOTATION_ID",
                f"Annotation pour `document_id` absent du manifeste : {doc_id}",
                doc_id=doc_id,
            )

        # Cohérence source_kind dans l'annotation si présent
        if "source_kind" in ann and ann["source_kind"] != "synthetic":
            add_error(
                "ANNOTATION_SOURCE_KIND_MISMATCH",
                f"`source_kind` dans l'annotation doit être 'synthetic' (reçu: {ann['source_kind']!r}).",
                doc_id=doc_id,
            )

        # Classe du document ('memoire' ou 'autre')
        doc_class = _extract_doc_class(ann)
        if not doc_class:
            # Repli éventuel sur le manifeste si la classe y est stockée
            m_doc = manifest_by_id.get(doc_id, {})
            doc_class = _extract_doc_class(m_doc)

        if doc_class not in ALLOWED_DOC_CLASSES:
            add_error(
                "INVALID_DOC_CLASS",
                f"Classe invalide ou manquante ({doc_class!r}). Attendu : {sorted(ALLOWED_DOC_CLASSES)}.",
                doc_id=doc_id,
            )
        else:
            class_counts[doc_class] += 1
            sp = doc_to_split.get(doc_id, "non_assigne")
            split_class_counts[sp][doc_class] += 1

        # Type de PDF (numérique vs scan simulé)
        m_doc = manifest_by_id.get(doc_id, {})
        pdf_kind = _extract_pdf_kind({**m_doc, **ann})
        pdf_kind_counts[pdf_kind] += 1

        # Vérification des 4 zones obligatoires et de leur convention bbox [xc, yc, w, h]
        zones = ann.get("zones")
        if not isinstance(zones, list):
            add_error(
                "INVALID_ZONES_STRUCTURE",
                "Le champ `zones` doit être une liste d'objets {label, bbox}.",
                doc_id=doc_id,
            )
            present_zones: set[str] = set()
        else:
            present_zones = set()
            for z_idx, z in enumerate(zones):
                if not isinstance(z, dict):
                    add_error(
                        "INVALID_ZONE_ITEM",
                        f"Zone #{z_idx} invalide (objet attendu).",
                        doc_id=doc_id,
                    )
                    continue
                z_label = z.get("label")
                z_bbox = z.get("bbox")
                if z_label not in ALLOWED_ZONE_LABELS:
                    add_error(
                        "INVALID_ZONE_LABEL",
                        f"Label de zone inconnu ({z_label!r}). Autorisés : {sorted(ALLOWED_ZONE_LABELS)}.",
                        doc_id=doc_id,
                    )
                else:
                    present_zones.add(str(z_label))
                    zone_label_counts[str(z_label)] += 1

                if not _is_valid_norm_bbox(z_bbox):
                    add_error(
                        "INVALID_BBOX",
                        f"Bbox invalide pour la zone '{z_label}' : {z_bbox!r}. Attendu [xc, yc, w, h] normalisé dans [0, 1] avec w>0, h>0.",
                        doc_id=doc_id,
                    )

        # Pour un mémoire, les 4 zones de page de garde sont attendues
        missing_zones = sorted(REQUIRED_ZONES - present_zones)
        if doc_class == "memoire" and missing_zones:
            add_error(
                "MISSING_MEMOIRE_ZONES",
                f"Zones manquantes pour un document 'memoire' : {missing_zones}.",
                doc_id=doc_id,
            )
        elif doc_class == "autre" and missing_zones:
            add_warning(
                "INCOMPLETE_AUTRE_ZONES",
                f"Zones absentes sur un document 'autre' : {missing_zones}.",
                doc_id=doc_id,
            )

        # Vérification des champs `fields` si présents
        fields = ann.get("fields")
        if fields is not None:
            if not isinstance(fields, dict):
                add_error(
                    "INVALID_FIELDS_TYPE",
                    "Le champ `fields` doit être un dictionnaire.",
                    doc_id=doc_id,
                )
            else:
                missing_fields = sorted(EXPECTED_FIELDS - set(fields.keys()))
                if missing_fields:
                    add_warning(
                        "MISSING_FIELDS_KEYS",
                        f"Clés absentes dans `fields` : {missing_fields}.",
                        doc_id=doc_id,
                    )
                for list_field in ("auteurs", "encadrants"):
                    if list_field in fields and not isinstance(fields[list_field], list):
                        add_error(
                            "INVALID_LIST_FIELD",
                            f"`fields.{list_field}` doit être une liste (ex: [] si absent).",
                            doc_id=doc_id,
                        )

        # Vérification optionnelle de la transcription associée si un dossier est fourni
        if trans_path and trans_path.exists():
            expected_txt = trans_path / f"{doc_id}.txt"
            expected_json = trans_path / f"{doc_id}.json"
            if not expected_txt.exists() and not expected_json.exists():
                add_warning(
                    "MISSING_TRANSCRIPTION",
                    f"Aucune transcription trouvée pour {doc_id} dans {trans_path}.",
                    doc_id=doc_id,
                )

    # 5. Vérification de la correspondance exacte manifeste <-> annotations
    only_in_manifest = sorted(set(manifest_by_id.keys()) - set(annotations_by_id.keys()))
    for did in only_in_manifest:
        add_error(
            "MISSING_ANNOTATION_FOR_DOC",
            f"Document présent dans le manifeste mais absent de annotations.json : {did}",
            doc_id=did,
        )

    # 6. Vérification de la présence des classes et de l'équilibre des exemples
    missing_classes = sorted(ALLOWED_DOC_CLASSES - set(class_counts.keys()))
    if missing_classes:
        add_error(
            "MISSING_CLASSES",
            f"Classe(s) absente(s) du corpus : {missing_classes}.",
        )

    total_labeled = sum(class_counts.values())
    balance_ratios: dict[str, float] = {}
    if total_labeled > 0:
        for cls_name in sorted(ALLOWED_DOC_CLASSES):
            ratio = class_counts.get(cls_name, 0) / total_labeled
            balance_ratios[cls_name] = round(ratio, 4)
            if ratio < 0.20:
                add_warning(
                    "CLASS_IMBALANCE",
                    f"Déséquilibre de classe détecté : '{cls_name}' représente {ratio:.1%} ({class_counts.get(cls_name, 0)}/{total_labeled}).",
                )

    # Vérification de l'équilibre par split
    for sp_name, c_counter in sorted(split_class_counts.items()):
        sp_total = sum(c_counter.values())
        for cls_name in sorted(ALLOWED_DOC_CLASSES):
            if c_counter.get(cls_name, 0) == 0 and sp_total > 0:
                add_warning(
                    "MISSING_CLASS_IN_SPLIT",
                    f"La classe '{cls_name}' est absente du split '{sp_name}' (total split = {sp_total}).",
                )

    # 7. Construction du rapport structuré
    is_coherent = len(errors) == 0
    report: dict[str, Any] = {
        "corpus_version": "v1",
        "source_kind_expected": "synthetic",
        "status": "VALIDE" if is_coherent else "INCOHERENT",
        "summary": {
            "manifest_documents_count": len(manifest_by_id),
            "annotations_count": len(annotations_by_id),
            "labeled_documents_count": total_labeled,
            "splits_detected": sorted(split_sets.keys()),
            "errors_count": len(errors),
            "warnings_count": len(warnings),
        },
        "class_distribution": {
            "counts": {k: class_counts.get(k, 0) for k in sorted(ALLOWED_DOC_CLASSES)},
            "ratios": balance_ratios,
            "missing_classes": missing_classes,
        },
        "split_distribution": {sp_name: dict(sorted(c_counter.items())) for sp_name, c_counter in sorted(split_class_counts.items())},
        "pdf_modality_distribution": dict(sorted(pdf_kind_counts.items())),
        "zone_label_counts": dict(sorted(zone_label_counts.items())),
        "errors": errors,
        "warnings": warnings,
    }

    # Sauvegarde JSON
    Path(report_json_path).write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    # Génération et sauvegarde du rapport texte lisible ("Rapport de cohérence des labels")
    lines = [
        "=" * 72,
        "RAPPORT DE COHÉRENCE DES LABELS — CORPUS SYNTHÉTIQUE V1",
        "=" * 72,
        f"Statut global       : {report['status']}",
        f"Documents manifeste : {report['summary']['manifest_documents_count']}",
        f"Annotations         : {report['summary']['annotations_count']}",
        f"Documents labellisés: {report['summary']['labeled_documents_count']}",
        f"Erreurs bloquantes  : {report['summary']['errors_count']}",
        f"Avertissements      : {report['summary']['warnings_count']}",
        "",
        "--- 1. PRÉSENCE ET ÉQUILIBRE DES CLASSES ---",
    ]
    for cls_name in sorted(ALLOWED_DOC_CLASSES):
        cnt = class_counts.get(cls_name, 0)
        pct = (cnt / total_labeled * 100.0) if total_labeled > 0 else 0.0
        lines.append(f"  * {cls_name:<12} : {cnt:>4} ({pct:6.2f}%)")

    lines.append("")
    lines.append("--- 2. RÉPARTITION PAR SPLIT (TRAIN / VALIDATION / TEST) ---")
    for sp_name in sorted(split_class_counts.keys()):
        c_dict = dict(sorted(split_class_counts[sp_name].items()))
        lines.append(f"  * {sp_name:<14} : {c_dict}")

    lines.append("")
    lines.append("--- 3. MODALITÉS PDF & ZONES ANNOTÉES ---")
    lines.append(f"  * Modalités PDF    : {dict(sorted(pdf_kind_counts.items()))}")
    lines.append(f"  * Occurrences zones: {dict(sorted(zone_label_counts.items()))}")

    lines.append("")
    lines.append(f"--- 4. ERREURS ({len(errors)}) ---")
    if not errors:
        lines.append("  Aucune erreur détectée.")
    else:
        for err in errors:
            doc_str = f" [{err['document_id']}]" if err["document_id"] else ""
            lines.append(f"  [ERREUR]{doc_str} {err['code']} : {err['message']}")

    lines.append("")
    lines.append(f"--- 5. AVERTISSEMENTS ({len(warnings)}) ---")
    if not warnings:
        lines.append("  Aucun avertissement.")
    else:
        for warn in warnings:
            doc_str = f" [{warn['document_id']}]" if warn["document_id"] else ""
            lines.append(f"  [WARN]{doc_str} {warn['code']} : {warn['message']}")

    lines.append("=" * 72)
    report_text = "\n".join(lines)

    Path(report_txt_path).write_text(report_text, encoding="utf-8")
    print(report_text)

    return report


# ---------------------------------------------------------------------------
# Lecture des fichiers du corpus au format des contrats (ajout du 18/12/2026)
# ---------------------------------------------------------------------------
# Le corpus produit par construire_corpus.py suit commun/contrats.py : `doc_id`,
# boîtes en pixels (x0, y0, x1, y1) en capitales, champs dans `champs`, découpage
# dans splits/decoupage.json. Ces fonctions le traduisent dans le format lu par
# verify_corpus_labels, sans changer une seule règle de l'audit.


def boite_normalisee(boite: dict[str, Any], largeur: int, hauteur: int) -> list[float]:
    """Boîte du contrat (pixels, coins) vers [xc, yc, w, h] normalisé."""
    x0, y0, x1, y1 = (float(boite[k]) for k in ("x0", "y0", "x1", "y1"))
    return [
        round((x0 + x1) / 2 / largeur, 6),
        round((y0 + y1) / 2 / hauteur, 6),
        round((x1 - x0) / largeur, 6),
        round((y1 - y0) / hauteur, 6),
    ]


def convertir_contrats(
    documents: dict[str, Any], annotations: dict[str, Any], decoupage: dict[str, Any] | None = None
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, list[str]]]:
    """Traduit documents.json, annotations.json et decoupage.json pour l'audit."""
    synthetique = documents.get("synthetique") is True
    manifeste = [
        {
            "document_id": d["doc_id"],
            "label": d["label"],
            "pdf_type": d.get("type_pdf", ""),
            "group_id": d.get("groupe", ""),
            "source_kind": "synthetic" if synthetique else "real",
        }
        for d in documents["documents"]
    ]
    par_doc: dict[str, dict[str, Any]] = {}
    for a in annotations["annotations"]:
        entree = par_doc.setdefault(a["doc_id"], {"document_id": a["doc_id"], "label": a["label"], "zones": [], "fields": a["champs"]})
        entree["zones"] += [{"label": b["classe"].lower(), "bbox": boite_normalisee(b, a["largeur"], a["hauteur"])} for b in a["boites"]]
    splits: dict[str, list[str]] = {}
    if decoupage:
        splits = {"train": decoupage.get("entrainement", []), "validation": decoupage.get("validation", [])}
    return manifeste, list(par_doc.values()), splits


def verifier_depuis_contrats(
    documents_path: str | Path,
    annotations_path: str | Path,
    decoupage_path: str | Path | None,
    sortie: str | Path,
    transcriptions_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Audit complet sur un corpus au format des contrats ; rapports écrits dans `sortie`."""
    sortie = Path(sortie)
    travail = sortie / "entrees_converties"
    (travail / "splits").mkdir(parents=True, exist_ok=True)
    decoupage = json.loads(Path(decoupage_path).read_text(encoding="utf-8")) if decoupage_path else None
    manifeste, annotations, splits = convertir_contrats(
        json.loads(Path(documents_path).read_text(encoding="utf-8")),
        json.loads(Path(annotations_path).read_text(encoding="utf-8")),
        decoupage,
    )
    (travail / "documents.json").write_text(json.dumps(manifeste, ensure_ascii=False), encoding="utf-8")
    (travail / "annotations.json").write_text(json.dumps(annotations, ensure_ascii=False), encoding="utf-8")
    for nom, ids in splits.items():
        (travail / "splits" / f"{nom}.txt").write_text("\n".join(ids) + "\n", encoding="utf-8")
    return verify_corpus_labels(
        travail / "documents.json",
        travail / "annotations.json",
        travail / "splits",
        transcriptions_dir,
        sortie / "rapport_coherence_labels.json",
        sortie / "rapport_coherence_labels.txt",
    )


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Audit de cohérence des labels du corpus synthétique")
    parser.add_argument("--documents", required=True, help="documents.json (contrat) du corpus")
    parser.add_argument("--annotations", required=True, help="annotations.json (contrat)")
    parser.add_argument("--decoupage", help="splits/decoupage.json")
    parser.add_argument("--transcriptions", help="dossier des transcriptions")
    parser.add_argument("--sortie", required=True, help="dossier des rapports")
    args = parser.parse_args()
    rapport = verifier_depuis_contrats(args.documents, args.annotations, args.decoupage, args.sortie, args.transcriptions)
    raise SystemExit(0 if rapport["status"] == "VALIDE" else 1)


if __name__ == "__main__":
    main()
