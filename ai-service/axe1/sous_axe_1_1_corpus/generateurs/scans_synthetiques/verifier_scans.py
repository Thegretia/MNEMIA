"""Vérifie que chaque scan simulé est bien rattaché à son doc_id source.

    python sous_axe_1_1_corpus/generateurs/scans_synthetiques/verifier_scans.py --sources data/synthetique/pdf --scans data/synthetique/scans
Contrôles (une ligne de rapport par scan) :
  1. le PDF source <doc_id>.pdf existe et son SHA-256 = source_sha256 du manifeste
  2. le PDF scanné existe et son SHA-256 = scan_sha256 ; idem pour la page de garde JPG
  3. scan_id = doc_id + "_SCAN", et les métadonnées du PDF scanné contiennent doc_id=<doc_id>
  4. même nombre de pages que la source ; aucune couche texte (c'est bien une image)
  5. manifeste marqué synthetique=true / niveau N0
  6. aucun orphelin : tout PDF source a son scan, tout fichier de scans/pdf est au manifeste,
     doc_id et scan_id uniques
Sortie : rapport_verification.json dans --scans ; code de retour 0 si tout est conforme, 1 sinon.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import pymupdf as fitz  # PyMuPDF (AGPL-3.0)

SUFFIXE_SCAN = "_SCAN"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def verifier_entree(e: dict, sources: Path, scans: Path) -> list[str]:
    err = []
    doc_id, scan_id = e.get("doc_id"), e.get("scan_id")
    if scan_id != f"{doc_id}{SUFFIXE_SCAN}":
        err.append(f"scan_id {scan_id!r} ne correspond pas à doc_id {doc_id!r}")
    if not e.get("synthetique") or e.get("niveau") != "N0":
        err.append("entrée non marquée synthetique/N0")
    src = sources / (e.get("source_fichier") or e.get("source_pdf") or f"{doc_id}.pdf")
    if src.stem != doc_id:
        err.append(f"nom du fichier source {src.name} différent du doc_id")
    if not src.exists():
        err.append(f"source absente : {src.name}")
    elif sha256(src) != e.get("source_sha256"):
        err.append("empreinte de la source modifiée")
    pdf = scans / e.get("scan_pdf", "")
    if not pdf.is_file():
        return err + [f"scan absent : {e.get('scan_pdf')}"]
    if sha256(pdf) != e.get("scan_sha256"):
        err.append("empreinte du scan modifiée")
    jpg = scans / e.get("page_garde_jpg", "")
    if not jpg.is_file():
        err.append("page de garde JPG absente")
    elif sha256(jpg) != e.get("page_garde_sha256"):
        err.append("empreinte de la page de garde modifiée")
    with fitz.open(pdf) as d:
        kw = (d.metadata or {}).get("keywords", "")
        if f"doc_id={doc_id};" not in kw + ";":
            err.append(f"métadonnées du scan sans doc_id={doc_id}")
        if d.page_count != e.get("nb_pages"):
            err.append(f"nb de pages {d.page_count} ≠ manifeste {e.get('nb_pages')}")
        if any(p.get_text().strip() for p in d):
            err.append("le scan contient une couche texte (ce n'est pas une image)")
        if src.exists():
            n_src = 1 if src.suffix.lower() != ".pdf" else fitz.open(src).page_count
            if n_src != d.page_count:
                err.append(f"nb de pages scan {d.page_count} ≠ source {n_src}")
    return err


def verifier(sources: Path, scans: Path) -> dict:
    man = json.loads((scans / "scans_manifest.json").read_text(encoding="utf-8"))
    entrees = man.get("scans", [])
    globales = []
    if not man.get("synthetique") or man.get("niveau") != "N0":
        globales.append("manifeste non marqué synthetique=true / niveau N0")
    for cle in ("doc_id", "scan_id"):
        doublons = [k for k, n in Counter(e.get(cle) for e in entrees).items() if n > 1]
        if doublons:
            globales.append(f"{cle} en double : {doublons}")
    au_manifeste = {e.get("doc_id") for e in entrees}
    exts = (".pdf", ".png", ".jpg", ".jpeg", ".tif", ".tiff")
    refuses = {r.get("doc_id") for r in man.get("refuses", [])}
    sans_scan = sorted(p.stem for p in sources.iterdir()
                       if p.suffix.lower() in exts and p.stem not in au_manifeste and p.stem not in refuses)
    if sans_scan:
        globales.append(f"sources sans scan : {sans_scan}")
    fichiers_connus = {Path(e.get("scan_pdf", "")).name for e in entrees}
    orphelins = sorted(p.name for p in (scans / "pdf").glob("*.pdf") if p.name not in fichiers_connus)
    if orphelins:
        globales.append(f"scans hors manifeste : {orphelins}")
    if man.get("refuses"):
        globales.append(f"sources refusées par le garde-fou N0 : {[r.get('doc_id') for r in man['refuses']]}")
    lignes = []
    for e in entrees:
        err = verifier_entree(e, sources, scans)
        lignes.append({"doc_id": e.get("doc_id"), "scan_id": e.get("scan_id"), "ok": not err, "erreurs": err})
    nb_ok = sum(l["ok"] for l in lignes)
    return {"conforme": not globales and nb_ok == len(lignes), "nb_scans": len(lignes), "nb_ok": nb_ok,
            "erreurs_globales": globales, "scans": lignes}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sources", type=Path, required=True)
    ap.add_argument("--scans", type=Path, required=True)
    a = ap.parse_args(argv)
    r = verifier(a.sources, a.scans)
    with open(a.scans / "rapport_verification.json", "w", encoding="utf-8") as f:
        json.dump(r, f, ensure_ascii=False, indent=2)
    for l in r["scans"]:
        print(("OK  " if l["ok"] else "ERR ") + f"{l['doc_id']} -> {l['scan_id']}" +
              ("" if l["ok"] else " : " + " ; ".join(l["erreurs"])))
    for g in r["erreurs_globales"]:
        print("ERR " + g)
    print(f"{r['nb_ok']}/{r['nb_scans']} scans rattachés ; conforme = {r['conforme']}")
    return 0 if r["conforme"] else 1


if __name__ == "__main__":
    sys.exit(main())
