"""Rapport d'exactitude O3 : OCR, extraction structurée et catalogue — tâche J4 d'EVENGUE Philomène.

Compare les champs extraits à la vérité terrain par ``doc_id``, calcule le taux de champs exactement corrects
(global et par champ) et range chaque erreur dans une catégorie (manquant, surplus, format ou casse, troncature
ou bruit OCR, valeur incorrecte, document orphelin).

Entrées de la chaîne (normalisées le 18/12) : ``extraction.json`` au contrat (``champs.<nom>.valeur``) et la
vérité de ``annotations.json`` (``champs``) ; l'égalité exacte suit ``commun.metriques.champ_exact`` (Unicode NFC,
espaces réduits, casse conservée, listes dans l'ordre), celle du chiffre O3 de la chaîne. Les anciens formats
(``fields`` ou champs à la racine) restent acceptés.

Sorties : ``resultats/1_4_extraction/rapport_exactitude_o3/`` (``rapport_exactitude_o3.json`` et ``.txt`` sans
identifiant ; ``erreurs_o3_detaillees.csv`` : identifiant, champ, catégorie, valeurs, sur données synthétiques).

Usage, depuis ``ai-service/axe1`` (MNEMIA_AXE1_DONNEES défini) :
    python -m sous_axe_1_4_extraction.rapport_exactitude_o3 [--extraction resultats/1_4_extraction/extraction_validation.json]
"""

from __future__ import annotations

import csv
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

# Champs standards du catalogue (le résumé n'est évalué que s'il existe dans la vérité terrain)
CORE_FIELDS: tuple[str, ...] = ("theme", "auteurs", "encadrants", "annee")
OPTIONAL_FIELDS: tuple[str, ...] = ("resume",)
ALL_EVAL_FIELDS: tuple[str, ...] = CORE_FIELDS + OPTIONAL_FIELDS

# Seuil cible défini pour la journée OCR / extraction structurée
TARGET_EXACT_ACCURACY: float = 0.55


def _strip_accents(text: str) -> str:
    """Supprime les diacritiques pour distinguer un écart d'accent d'une erreur de fond."""
    normalized = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in normalized if not unicodedata.combining(ch))


def _normalize_scalar(value: Any) -> str:
    """Normalise une valeur scalaire (chaîne, année, etc.) sans modifier le sens (NFC, comme champ_exact)."""
    if value is None:
        return ""
    text = unicodedata.normalize("NFC", str(value)).strip()
    text = re.sub(r"\s+", " ", text)
    return text


def _normalize_list_field(value: Any) -> list[str]:
    """
    Normalise un champ multi-valeurs (ex. auteurs, encadrants) en liste triée
    d'éléments nettoyés, en acceptant une liste ou une chaîne séparée par ; / | / ,.
    """
    if value is None:
        return []
    if isinstance(value, list):
        raw_items = value
    else:
        text = str(value).strip()
        if not text:
            return []
        raw_items = re.split(r"\s*(?:;|/|\||\band\b|\bet\b)\s*", text, flags=re.IGNORECASE)

    cleaned: list[str] = []
    for item in raw_items:
        s = re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(item)).strip())
        if s:
            cleaned.append(s)
    return cleaned


def _canonical_key(value: Any, is_list: bool) -> str:
    """Clé canonique (minuscules, sans accents, ponctuation légère) pour détecter FORMAT_OU_CASSE."""
    if is_list:
        items = [_strip_accents(x).lower() for x in _normalize_list_field(value)]
        items = [re.sub(r"[^\w\s]", " ", it) for it in items]
        items = [re.sub(r"\s+", " ", it).strip() for it in items if it.strip()]
        return " | ".join(sorted(items))

    text = _strip_accents(_normalize_scalar(value)).lower()
    text = re.sub(r"[^\w\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _token_overlap_ratio(pred_key: str, gt_key: str) -> float:
    """Calcule un ratio de recouvrement de mots (Jaccard) pour distinguer troncature vs erreur totale."""
    p_tokens = set(pred_key.split())
    g_tokens = set(gt_key.split())
    if not p_tokens or not g_tokens:
        return 0.0
    return len(p_tokens & g_tokens) / len(p_tokens | g_tokens)


def _is_empty_value(value: Any, is_list: bool) -> bool:
    """Indique si un champ est vide/absent (règle : champs absents laissés vides)."""
    if is_list:
        return len(_normalize_list_field(value)) == 0
    return _normalize_scalar(value) == ""


def _values_exact_equal(pred_val: Any, gt_val: Any, is_list: bool) -> bool:
    """Vérifie l'égalité exacte stricte (copie fidèle attendue, notamment pour le résumé)."""
    if is_list:
        return _normalize_list_field(pred_val) == _normalize_list_field(gt_val)
    return _normalize_scalar(pred_val) == _normalize_scalar(gt_val)


def classify_field_error(
    field_name: str,
    pred_val: Any,
    gt_val: Any,
) -> tuple[bool, str, str]:
    """
    Évalue un champ extrait face à sa vérité terrain.

    Retourne :
        (is_exact_match, error_category, detail_message)
        Si `is_exact_match` est True, `error_category` vaut "OK".
    """
    is_list = field_name in {"auteurs", "encadrants"}

    # 1. Correspondance exacte stricte
    if _values_exact_equal(pred_val, gt_val, is_list=is_list):
        return True, "OK", "Correspondance exacte."

    gt_empty = _is_empty_value(gt_val, is_list=is_list)
    pred_empty = _is_empty_value(pred_val, is_list=is_list)

    # 2. Cas d'absence / hallucination
    if gt_empty and pred_empty:
        # Deux champs vides sont cohérents en absence de contenu
        return True, "OK", "Champ absent attendu et laissé vide."
    if not gt_empty and pred_empty:
        return False, "MANQUANT", "Valeur attendue absente ou vide dans l'extraction."
    if gt_empty and not pred_empty:
        return False, "HALLUCINATION_OU_SURPLUS", "Valeur extraite alors que le champ est absent/vide en GT."

    # 3. Écart de format, casse, accents ou ordre de liste
    pred_canon = _canonical_key(pred_val, is_list=is_list)
    gt_canon = _canonical_key(gt_val, is_list=is_list)
    if pred_canon == gt_canon and field_name != "resume":
        return False, "FORMAT_OU_CASSE", "Contenu équivalent mais écart de casse/ponctuation/séparateur."

    # 4. Recouvrement partiel (bruit OCR, troncature ou copie partielle du résumé)
    overlap = _token_overlap_ratio(pred_canon, gt_canon)
    if overlap >= 0.35:
        return (
            False,
            "TRONCATURE_OU_BRUIT_OCR",
            f"Recouvrement partiel des tokens ({overlap:.2f}) : bruit OCR ou troncature probable.",
        )

    # 5. Désaccord franc
    return False, "VALEUR_INCORRECTE", "Valeur extraite incompatible avec la vérité terrain."


def _champs(payload: dict[str, Any]) -> dict[str, Any]:
    """Champs d'un enregistrement : ``champs`` du contrat (``{"valeur": …}`` ou valeur directe), ``fields``, ou racine."""
    if isinstance(payload.get("champs"), dict):
        return {k: (v.get("valeur") if isinstance(v, dict) else v) for k, v in payload["champs"].items()}
    fields = payload.get("fields")
    return fields if isinstance(fields, dict) else payload


def _extract_records_map(raw: Any, label: str) -> dict[str, dict[str, Any]]:
    """
    Charge un JSON d'extractions ou de vérité terrain sous forme de dictionnaire {doc_id: fields_dict}.
    Accepte :
      - une liste d'objets comportant `doc_id` (et éventuellement `fields` ou champs à la racine),
      - un dict `{doc_id: {...}}`,
      - un dict `{"documents": [...]}` ou `{"records": [...]}`.
    """
    records: list[tuple[str, dict[str, Any]]] = []

    if isinstance(raw, dict):
        for container_key in ("documents", "annotations", "records", "items", "extractions"):
            if isinstance(raw.get(container_key), list):
                raw = raw[container_key]
                break

    if isinstance(raw, dict):
        for doc_id, payload in raw.items():
            if isinstance(payload, dict):
                records.append((str(doc_id).strip(), _champs(payload)))
    elif isinstance(raw, list):
        for item in raw:
            if not isinstance(item, dict):
                continue
            doc_id = str(item.get("doc_id") or item.get("document_id") or "").strip()
            if not doc_id:
                continue
            records.append((doc_id, _champs(item)))
    else:
        raise ValueError(f"Format JSON non supporté pour {label}.")

    mapping: dict[str, dict[str, Any]] = {}
    for doc_id, fields in records:
        if doc_id in mapping:
            raise ValueError(f"Doublon de doc_id '{doc_id}' détecté dans {label}.")
        mapping[doc_id] = fields
    return mapping


def compute_o3_accuracy_report(
    predictions_path: str | Path,
    ground_truth_path: str | Path,
    output_dir: str | Path = "rapport_o3",
    target_accuracy: float = TARGET_EXACT_ACCURACY,
) -> dict[str, Any]:
    """
    Calcule le taux de champs exactement corrects et catégorise les erreurs
    pour le livrable 'Rapport d'exactitude O3'.
    """
    pred_map = _extract_records_map(
        json.loads(Path(predictions_path).read_text(encoding="utf-8")),
        label="predictions/extractions",
    )
    gt_map = _extract_records_map(
        json.loads(Path(ground_truth_path).read_text(encoding="utf-8")),
        label="ground_truth",
    )

    all_doc_ids = sorted(set(pred_map.keys()) | set(gt_map.keys()))
    missing_in_pred = sorted(set(gt_map.keys()) - set(pred_map.keys()))
    extra_in_pred = sorted(set(pred_map.keys()) - set(gt_map.keys()))

    total_fields_evaluated = 0
    total_exact_matches = 0
    error_counts: Counter[str] = Counter()

    per_field_stats: dict[str, dict[str, Any]] = {
        field: {
            "evaluated": 0,
            "exact_matches": 0,
            "exact_accuracy": 0.0,
            "errors_by_category": Counter(),
        }
        for field in ALL_EVAL_FIELDS
    }

    error_rows: list[dict[str, Any]] = []

    for doc_id in all_doc_ids:
        gt_fields = gt_map.get(doc_id, {})
        pred_fields = pred_map.get(doc_id, {})

        # Détermine quels champs sont évalués sur ce document
        fields_to_check = list(CORE_FIELDS)
        for opt in OPTIONAL_FIELDS:
            if opt in gt_fields or opt in pred_fields:
                fields_to_check.append(opt)

        for field in fields_to_check:
            gt_val = gt_fields.get(field)
            pred_val = pred_fields.get(field)

            # Si le document est absent côté prédiction, tout champ GT non vide est MANQUANT
            if doc_id not in pred_map:
                is_ok = _is_empty_value(gt_val, is_list=field in {"auteurs", "encadrants"})
                category = "OK" if is_ok else "MANQUANT"
                detail = "Document absent des extractions." if not is_ok else "Document absent, champ vide attendu."
            elif doc_id not in gt_map:
                is_ok = False
                category = "DOC_ORPHELIN"
                detail = "doc_id présent dans l'extraction mais absent de la vérité terrain."
            else:
                is_ok, category, detail = classify_field_error(field, pred_val, gt_val)

            total_fields_evaluated += 1
            stats = per_field_stats[field]
            stats["evaluated"] += 1

            if is_ok:
                total_exact_matches += 1
                stats["exact_matches"] += 1
            else:
                error_counts[category] += 1
                stats["errors_by_category"][category] += 1
                error_rows.append(
                    {
                        "doc_id": doc_id,
                        "field": field,
                        "error_category": category,
                        "gt_value": json.dumps(gt_val, ensure_ascii=False),
                        "pred_value": json.dumps(pred_val, ensure_ascii=False),
                        "detail": detail,
                    }
                )

    overall_accuracy = total_exact_matches / total_fields_evaluated if total_fields_evaluated > 0 else 0.0

    per_field_summary: dict[str, Any] = {}
    for field, stats in per_field_stats.items():
        ev = stats["evaluated"]
        ok = stats["exact_matches"]
        per_field_summary[field] = {
            "evaluated": ev,
            "exact_matches": ok,
            "exact_accuracy": round(ok / ev, 4) if ev > 0 else None,
            "errors_by_category": dict(sorted(stats["errors_by_category"].items())),
        }

    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # Export CSV détaillé des erreurs pour revue et correction
    csv_path = out_dir / "erreurs_o3_detaillees.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["doc_id", "field", "error_category", "gt_value", "pred_value", "detail"],
        )
        writer.writeheader()
        writer.writerows(error_rows)

    report = {
        "livrable": "Rapport d'exactitude O3",
        "responsable": "EVENGUE Philomene",
        "target_exact_accuracy": target_accuracy,
        "target_reached": overall_accuracy >= target_accuracy,
        "documents": {
            "total_compared": len(all_doc_ids),
            "missing_in_predictions": missing_in_pred,
            "extra_in_predictions": extra_in_pred,
        },
        "overall": {
            "fields_evaluated": total_fields_evaluated,
            "exact_matches": total_exact_matches,
            "total_errors": total_fields_evaluated - total_exact_matches,
            "exact_accuracy": round(overall_accuracy, 4),
        },
        "errors_by_category": dict(sorted(error_counts.items())),
        "per_field": per_field_summary,
    }

    json_path = out_dir / "rapport_exactitude_o3.json"
    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    # Rapport texte lisible
    lines = [
        "=" * 74,
        "RAPPORT D'EXACTITUDE O3 — OCR, EXTRACTION STRUCTURÉE ET CATALOGUE",
        "=" * 74,
        f"Documents évalués       : {len(all_doc_ids)} (manquants={len(missing_in_pred)}, orphelins={len(extra_in_pred)})",
        f"Champs évalués          : {total_fields_evaluated}",
        f"Champs exactement OK    : {total_exact_matches}",
        f"Taux d'exactitude exact : {overall_accuracy:.2%} (cible >= {target_accuracy:.0%} -> "
        f"{'ATTEINTE' if overall_accuracy >= target_accuracy else 'SOUS CIBLE'})",
        "",
        "--- EXACTITUDE PAR CHAMP ---",
    ]
    for field, info in per_field_summary.items():
        acc_str = f"{info['exact_accuracy']:.2%}" if info["exact_accuracy"] is not None else "N/A"
        lines.append(f"  * {field:<12} : {acc_str:>7} ({info['exact_matches']}/{info['evaluated']}) | erreurs={info['errors_by_category']}")

    lines.append("")
    lines.append("--- CATÉGORIES D'ERREURS ---")
    if not error_counts:
        lines.append("  Aucune erreur détectée.")
    else:
        for cat, count in error_counts.most_common():
            lines.append(f"  * {cat:<26} : {count}")

    lines.append("=" * 74)
    txt_content = "\n".join(lines)
    (out_dir / "rapport_exactitude_o3.txt").write_text(txt_content, encoding="utf-8")
    print(txt_content)

    return report


def main(argv: list[str] | None = None) -> int:
    import argparse

    from commun.config import RACINE_AXE1, charger_configuration

    config = charger_configuration()
    dossier = RACINE_AXE1 / "resultats" / "1_4_extraction"
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--extraction", type=Path, default=dossier / "extraction_validation.json")
    ap.add_argument("--verite", type=Path, default=config.chemin("annotations"))
    ap.add_argument("--sortie", type=Path, default=dossier / "rapport_exactitude_o3")
    a = ap.parse_args(argv)
    extraites = _extract_records_map(json.loads(a.extraction.read_text(encoding="utf-8")), "extraction")
    verite = _extract_records_map(json.loads(a.verite.read_text(encoding="utf-8")), "vérité")
    gardees = {i: verite[i] for i in extraites if i in verite}  # vérité des seuls documents extraits (mémoires)
    chemin_verite = a.sortie / "_verite_documents_extraits.json"
    a.sortie.mkdir(parents=True, exist_ok=True)
    chemin_verite.write_text(json.dumps(gardees, ensure_ascii=False), encoding="utf-8")
    try:
        rapport = compute_o3_accuracy_report(a.extraction, chemin_verite, a.sortie, float(config.section("extraction")["exactitude_cible"]))
    finally:
        chemin_verite.unlink()
    return 0 if rapport["target_reached"] else 1


def _demo() -> None:
    """Exemple local minimal (ancien format), conservé pour référence."""
    demo_dir = Path("_demo_o3")
    demo_dir.mkdir(exist_ok=True)

    gt_demo = [
        {
            "doc_id": "doc_0001",
            "fields": {
                "theme": "Classification multimodale de mémoires",
                "auteurs": ["Alice Dupont"],
                "encadrants": ["Dr Martin"],
                "annee": "2026",
            },
        }
    ]
    pred_demo = [
        {
            "doc_id": "doc_0001",
            "fields": {
                "theme": "Classification multimodale de mémoires",
                "auteurs": ["alice dupont"],
                "encadrants": [],
                "annee": "2026",
            },
        }
    ]

    gt_file = demo_dir / "gt.json"
    pred_file = demo_dir / "extraction.json"
    gt_file.write_text(json.dumps(gt_demo, ensure_ascii=False, indent=2), encoding="utf-8")
    pred_file.write_text(json.dumps(pred_demo, ensure_ascii=False, indent=2), encoding="utf-8")

    compute_o3_accuracy_report(pred_file, gt_file, output_dir=demo_dir / "sortie")


if __name__ == "__main__":
    raise SystemExit(main())
