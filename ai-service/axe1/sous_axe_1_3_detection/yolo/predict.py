"""Prédiction des 4 zones sur des PDF ou des images -> predictions.json (format du contrat).

    # un dossier de PDF et d'images (page 1 de chaque PDF)
    python predict.py --weights weights/detecteur_yolov8n.pt --inputs /chemin/docs --out predictions/predictions.json
    # les pages d'un split (doc_id -> image)
    python predict.py --weights ... --images-dir /chemin/pages --split <splits>/val.json --out ...
    # pipeline : avec les seuils réglés en validation, et redressement des photos tournées
    python predict.py --weights ... --inputs photo.jpg --thresholds configs/seuils_detecteur.json --auto-rotate --out ...

Sorties :
  --out                 predictions.json : une entrée par document LU, boîtes [x, y, w, h] en pixels
                        de la page (PDF rendu à 200 dpi), au plus une par classe.
  <out>.rapport.json    erreurs (document illisible, PDF chiffré…), avertissements, temps par page.
Un document illisible n'apparaît PAS dans predictions.json (une liste vide voudrait dire « rien
détecté ») : il est listé dans le rapport. Code de sortie : 0 si tout est lu, 1 si au moins une
erreur avec --strict, 2 si le modèle ou les arguments sont inutilisables.

Pour mesurer la mAP, lancer SANS --thresholds (la courbe a besoin des scores bas).
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import find_image, load_split_ids, save_json  # noqa: E402
from detecteur import (EXT_IMAGES, Detecteur, EntreeInvalide, ModeleInvalide,  # noqa: E402
                       charger_page)

EXT_ACCEPTEES = EXT_IMAGES | {".pdf"}


def lister_entrees(inputs: list[Path], images_dir: Path | None, split: Path | None):
    """Renvoie [(doc_id, chemin | None)] ; chemin None = image introuvable pour ce doc_id."""
    if split:
        if images_dir is None:
            raise SystemExit("--split demande aussi --images-dir")
        return [(d, find_image(images_dir, d)) for d in load_split_ids(split)]
    paires = []
    for e in inputs:
        if e.is_dir():
            paires += [(p.stem, p) for p in sorted(e.iterdir())
                       if p.is_file() and p.suffix.lower() in EXT_ACCEPTEES]
        else:
            paires.append((e.stem, e))
    return paires


def dedoublonner(paires):
    """Deux fichiers avec le même nom de base (S001.pdf et S001.png) : suffixe explicite."""
    vus: dict[str, int] = {}
    out = []
    for doc_id, p in paires:
        if doc_id in vus:
            vus[doc_id] += 1
            nouveau = f"{doc_id}__{(p.suffix.lstrip('.') if p else 'x')}{vus[doc_id]}"
            out.append((nouveau, p, f"doc_id en double, renommé {nouveau}"))
        else:
            vus[doc_id] = 1
            out.append((doc_id, p, None))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--weights", type=Path, required=True)
    ap.add_argument("--inputs", type=Path, nargs="*", default=[], help="fichiers PDF/images ou dossiers")
    ap.add_argument("--images-dir", type=Path)
    ap.add_argument("--split", type=Path, help="splits/<split>.json (avec --images-dir)")
    ap.add_argument("--page", type=int, default=1, help="page du PDF à lire (page de garde = 1)")
    ap.add_argument("--thresholds", type=Path, help="seuils par classe (eval_map.py --tune)")
    ap.add_argument("--auto-rotate", action="store_true", help="essayer 4 orientations (photos)")
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--version", default="v0.1", help="versions.detecteur dans la sortie")
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--strict", action="store_true", help="code de sortie 1 si un document échoue")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)

    if not a.inputs and not a.split:
        ap.error("donner --inputs ou --split/--images-dir")
    try:
        det = Detecteur(a.weights, seuils=a.thresholds, imgsz=a.imgsz, device=a.device, version=a.version)
    except ModeleInvalide as e:
        print(f"ERREUR modèle : {e}", file=sys.stderr)
        return 2

    preds, erreurs, avert, temps = [], [], [], []
    for doc_id, chemin, note in dedoublonner(lister_entrees(a.inputs, a.images_dir, a.split)):
        if note:
            avert.append({"doc_id": doc_id, "message": note})
        if chemin is None:
            erreurs.append({"doc_id": doc_id, "erreur": "image introuvable dans --images-dir"})
            continue
        t0 = time.perf_counter()
        try:
            page = charger_page(chemin, page=a.page)
            if a.auto_rotate:
                boites, angle = det.detecter_orientation(page.image)
                if angle:
                    page.avertissements.append(f"page tournée de {angle}° avant détection")
            else:
                boites = det.detecter(page.image)
        except EntreeInvalide as e:
            erreurs.append({"doc_id": doc_id, "fichier": str(chemin), "erreur": str(e)})
            continue
        except Exception as e:  # noqa: BLE001 — un document ne doit pas arrêter le lot
            erreurs.append({"doc_id": doc_id, "fichier": str(chemin),
                            "erreur": f"erreur inattendue : {type(e).__name__}: {e}"})
            continue
        dt = time.perf_counter() - t0
        temps.append(dt)
        avert += [{"doc_id": doc_id, "message": m} for m in page.avertissements]
        preds.append({"doc_id": doc_id, "boites": [b.to_dict() for b in boites],
                      "methode_detection": "yolo", "versions": {"detecteur": a.version}})

    save_json(preds, a.out)
    temps.sort()
    rapport = {
        "documents_lus": len(preds), "documents_en_erreur": len(erreurs),
        "classes_absentes": {c: sum(1 for p in preds if c not in {b["label"] for b in p["boites"]})
                             for c in ("titre", "auteurs", "encadrants", "annee")},
        "temps_s": {"median": round(temps[len(temps) // 2], 3), "max": round(temps[-1], 3)} if temps else None,
        "erreurs": erreurs, "avertissements": avert,
    }
    chemin_rapport = a.out.with_suffix(".rapport.json")
    save_json(rapport, chemin_rapport)
    print(f"{len(preds)} documents -> {a.out} ; {len(erreurs)} en erreur ; rapport : {chemin_rapport}")
    if temps:
        print(f"temps par page : médiane {temps[len(temps)//2]:.2f} s, max {temps[-1]:.2f} s (budget pipeline 30 s)")
    for e in erreurs[:10]:
        print("  ERREUR", e["doc_id"], ":", e["erreur"])
    return 1 if (a.strict and erreurs) else 0


if __name__ == "__main__":
    sys.exit(main())
