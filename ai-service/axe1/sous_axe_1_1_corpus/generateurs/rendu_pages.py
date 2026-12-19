"""Rend les pages des PDF synthétiques en images et contrôle dimensions / orientation.

Identifiant : celui de la chaîne (MNM-XXXXXX), lu dans le nom du PDF (MNM-500123.pdf).
Chaque image est nommée comme les pages de la chaîne : <doc_id>_p1.png, _p2.png...
Un PDF dont le nom ne porte pas d'identifiant est signalé (doc_id_hors_contrat) et n'est pas rendu.
Sortie : <out>/<doc_id>_p<N>.png et <out>/pages_index.csv
(doc_id, fichier, page, image, largeur_px, hauteur_px, orientation, alertes).
"""
import argparse
import csv
import json
import pathlib
import sys

import numpy as np
import pymupdf

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from commun.corpus import doc_id_depuis_nom, id_source_du_scan, plage_de

CHAMPS = ["doc_id", "fichier", "page", "image", "largeur_px", "hauteur_px", "orientation", "alertes"]


def lire_ids(manifest):
    """Identifiants d'un manifeste : documents.json, ou CSV à colonne doc_id (ou document_id)."""
    manifest = pathlib.Path(manifest)
    if manifest.suffix.lower() == ".json":
        return {d["doc_id"] for d in json.loads(manifest.read_text(encoding="utf-8"))["documents"]}
    with open(manifest, newline="", encoding="utf-8") as f:
        lecteur = csv.DictReader(f)
        col = next((c for c in ("doc_id", "document_id") if c in (lecteur.fieldnames or [])), None)
        if col is None:
            raise SystemExit("colonne doc_id introuvable dans le manifeste")
        return {r[col] for r in lecteur}


def image_de_reference(ref, doc_id):
    """Couverture source d'un scan simulé (identifiant source), ou du document lui-même."""
    candidats = [doc_id]
    if plage_de(doc_id) == "scan":
        candidats.insert(0, id_source_du_scan(doc_id))
    return next((pathlib.Path(ref) / f"{c}.png" for c in candidats if (pathlib.Path(ref) / f"{c}.png").exists()), None)


def petite_vignette(pix):
    """Image grise 62 x 88 (normalisée) pour comparer deux pages."""
    img = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width, pix.n)
    gris = img[..., :3].mean(axis=2)
    h, w = gris.shape
    ys = np.linspace(0, h - 1, 88).astype(int)
    xs = np.linspace(0, w - 1, 62).astype(int)
    v = gris[np.ix_(ys, xs)]
    return (v - v.mean()) / (v.std() + 1e-6)


def orientation_vs_reference(vignette, ref_png, marge=0.25):
    """Compare la page rendue à l'image source.

    Retourne 180 seulement si la correspondance à l'envers dépasse nettement
    (de `marge`) la correspondance à l'endroit ; sinon 0. Les pages au gabarit
    quasi symétrique ou très dégradées donnent des scores proches : elles ne
    sont pas signalées à tort.
    """
    r = petite_vignette(pymupdf.Pixmap(str(ref_png)))
    endroit = float((r * vignette).mean())
    envers = float((np.rot90(r, 2) * vignette).mean())
    return 180 if envers - endroit > marge else 0


def main(src, out, manifest=None, dpi=150, largeur=1240, hauteur=1754, tol=2, ref=None):
    src, out = pathlib.Path(src), pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    ids = lire_ids(manifest) if manifest else None
    lignes = []
    for pdf in sorted(src.glob("*.pdf")):
        doc_id = doc_id_depuis_nom(pdf.name)
        if doc_id is None:
            lignes.append(dict(doc_id="", fichier=pdf.name, page=0, alertes="doc_id_hors_contrat"))
            continue
        try:
            doc = pymupdf.open(pdf)
        except Exception as e:  # fichier illisible : on isole l'erreur, le lot continue
            lignes.append(dict(doc_id=doc_id, fichier=pdf.name, page=0, alertes=f"ERREUR: {e}"))
            continue
        for i, page in enumerate(doc, start=1):
            pix = page.get_pixmap(matrix=pymupdf.Matrix(dpi / 72, dpi / 72), alpha=False)
            nom = f"{doc_id}_p{i}.png"
            pix.save(out / nom)
            w, h = pix.width, pix.height
            al = []
            if ids is not None and doc_id not in ids:
                al.append("doc_id_absent_du_manifeste")
            if w > h:
                al.append("paysage")
            if abs(w - largeur) > tol or abs(h - hauteur) > tol:
                al.append(f"dimensions_{w}x{h}_attendu_{largeur}x{hauteur}")
            if page.rotation:
                al.append(f"rotation_pdf_{page.rotation}")
            if ref and i == 1:
                r = image_de_reference(ref, doc_id)
                if r is not None:
                    ang = orientation_vs_reference(petite_vignette(pix), r)
                    if ang:
                        al.append(f"page_tournee_{ang}")
                else:
                    al.append("image_source_absente")
            lignes.append(dict(doc_id=doc_id, fichier=pdf.name, page=i, image=nom, largeur_px=w, hauteur_px=h,
                               orientation="paysage" if w > h else "portrait",
                               alertes=";".join(al) or "ok"))
    with open(out / "pages_index.csv", "w", newline="", encoding="utf-8") as f:
        ecrivain = csv.DictWriter(f, fieldnames=CHAMPS)
        ecrivain.writeheader()
        ecrivain.writerows(lignes)
    nb_alertes = sum(1 for r in lignes if r["alertes"] != "ok")
    print(f"{len(lignes)} pages, {nb_alertes} alertes")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--src", required=True, help="dossier des PDF")
    ap.add_argument("--out", required=True, help="dossier de sortie des images")
    ap.add_argument("--manifest", help="documents.json ou CSV à colonne doc_id")
    ap.add_argument("--ref", help="dossier des couvertures sources (<doc_id>.png) pour tester l'orientation")
    ap.add_argument("--dpi", type=int, default=150)
    a = ap.parse_args()
    main(a.src, a.out, a.manifest, a.dpi, ref=a.ref)
