"""Tests des contrôles de cohérence des doc_id et de l'inventaire (HALIMATOU)."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from PIL import Image

from sous_axe_1_1_corpus.controles.verifier_coherence import (
    COLONNES_CATALOGUE,
    controler_detection,
    controler_extraction,
    controler_inventaire,
    main,
)

IDS = ["MNM-000001", "MNM-000002"]


def _dataset(racine: Path, splits: dict[str, list[str]]) -> Path:
    for split, ids in splits.items():
        (racine / "images" / split).mkdir(parents=True, exist_ok=True)
        (racine / "labels" / split).mkdir(parents=True, exist_ok=True)
        for doc_id in ids:
            Image.new("RGB", (20, 30), "white").save(racine / "images" / split / f"{doc_id}.png")
            (racine / "labels" / split / f"{doc_id}.txt").write_text("0 0.5 0.2 0.6 0.1\n3 0.5 0.9 0.2 0.05\n", encoding="utf-8")
    return racine


def _codes(rapport) -> set[str]:
    return {e["code"] for e in rapport.erreurs}


def test_detection_valide(tmp_path):
    rapport = controler_detection(_dataset(tmp_path, {"train": [IDS[0]], "val": [IDS[1]]}), set(IDS))
    assert rapport.valide and rapport.compteurs["images"] == 2


def test_detection_fichiers_manquants_et_orphelins(tmp_path):
    dataset = _dataset(tmp_path, {"train": IDS})
    (dataset / "labels" / "train" / f"{IDS[0]}.txt").unlink()
    (dataset / "labels" / "train" / "MNM-000099.txt").write_text("0 0.5 0.5 0.1 0.1\n", encoding="utf-8")
    assert {"label_manquant", "label_orphelin"} <= _codes(controler_detection(dataset))


def test_detection_boites_invalides(tmp_path):
    dataset = _dataset(tmp_path, {"train": [IDS[0]]})
    (dataset / "labels" / "train" / f"{IDS[0]}.txt").write_text("7 0.5 0.5 0.1 0.1\n0 1.5 0.5 0.1 0.1\n0 0.5 0.5\n", encoding="utf-8")
    assert {"classe_inconnue", "boite_hors_page", "label_format"} <= _codes(controler_detection(dataset))


def test_detection_fuite_hors_manifeste_et_image_illisible(tmp_path):
    dataset = _dataset(tmp_path, {"train": [IDS[0]], "val": [IDS[0]]})
    (dataset / "images" / "train" / f"{IDS[0]}.png").write_bytes(b"pas une image")
    codes = _codes(controler_detection(dataset, {IDS[1]}))
    assert {"fuite_entre_splits", "hors_manifeste", "image_illisible"} <= codes


def test_detection_dataset_absent(tmp_path):
    assert "dataset_absent" in _codes(controler_detection(tmp_path))


def _extraction(chemin: Path, ids: list[str]) -> None:
    documents = [
        {
            "doc_id": i,
            "source": "natif",
            "nb_pages": 1,
            "temps_cpu_s": 0.1,
            "champs": {
                "theme": {"valeur": f"Titre {i}"},
                "auteurs": {"valeur": ["A B", "C D"]},
                "encadrants": {"valeur": []},
                "annee": {"valeur": "2020"},
                "resume": {"valeur": None},
            },
        }
        for i in ids
    ]
    chemin.write_text(json.dumps({"version_contrat": "1.0", "documents": documents}), encoding="utf-8")


def _catalogue(chemin: Path, ids: list[str], colonnes=COLONNES_CATALOGUE) -> None:
    with chemin.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=colonnes, lineterminator="\n")
        w.writeheader()
        for i in ids:
            w.writerow(
                {
                    "doc_id": i,
                    "theme": f"Titre {i}",
                    "auteurs": "A B ; C D",
                    "annee": "2020",
                    "type_pdf": "natif",
                    "source_extraction": "natif",
                }
            )


def test_extraction_catalogue_coherents(tmp_path):
    _extraction(tmp_path / "e.json", IDS)
    _catalogue(tmp_path / "c.csv", IDS)
    assert controler_extraction(tmp_path / "e.json", tmp_path / "c.csv", set(IDS)).valide


def test_extraction_orphelins_doublons_et_valeurs(tmp_path):
    _extraction(tmp_path / "e.json", IDS)
    _catalogue(tmp_path / "c.csv", [IDS[0], IDS[0], "MNM-000050"])
    codes = _codes(controler_extraction(tmp_path / "e.json", tmp_path / "c.csv", {IDS[0]}))
    assert {"catalogue_en_double", "sans_ligne_catalogue", "ligne_orpheline", "hors_manifeste"} <= codes
    _catalogue(tmp_path / "c2.csv", IDS)
    texte = (tmp_path / "c2.csv").read_text(encoding="utf-8").replace("2020", "1999")
    (tmp_path / "c2.csv").write_text(texte, encoding="utf-8")
    assert "valeur_differente" in _codes(controler_extraction(tmp_path / "e.json", tmp_path / "c2.csv"))


def test_catalogue_colonnes_incorrectes(tmp_path):
    _extraction(tmp_path / "e.json", IDS)
    _catalogue(
        tmp_path / "c.csv",
        IDS,
        colonnes=["doc_id", "theme", "auteurs", "encadrants", "annee", "resume", "type_pdf", "source_extraction"][::-1],
    )
    assert "colonnes" in _codes(controler_extraction(tmp_path / "e.json", tmp_path / "c.csv"))


def test_inventaire_present_et_manquant(tmp_path):
    (tmp_path / "a.json").write_text("{}", encoding="utf-8")
    rapport = controler_inventaire(tmp_path, ["a.json", "b.csv"], tmp_path / "inv.csv", tmp_path / "sha.txt")
    assert _codes(rapport) == {"artefact_manquant"}
    lignes = list(csv.DictReader((tmp_path / "inv.csv").open(encoding="utf-8")))
    assert lignes[0]["present"] == "oui" and len(lignes[0]["sha256"]) == 64 and lignes[1]["present"] == "non"
    assert "a.json" in (tmp_path / "sha.txt").read_text(encoding="utf-8")


def test_ligne_de_commande_code_de_sortie(tmp_path, capsys):
    _extraction(tmp_path / "e.json", IDS)
    _catalogue(tmp_path / "c.csv", IDS)
    ok = main(
        [
            "extraction",
            "--extraction",
            str(tmp_path / "e.json"),
            "--catalogue",
            str(tmp_path / "c.csv"),
            "--rapport",
            str(tmp_path / "r.json"),
        ]
    )
    assert ok == 0 and json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))["valide"] is True
    _catalogue(tmp_path / "c.csv", [IDS[0]])
    assert main(["extraction", "--extraction", str(tmp_path / "e.json"), "--catalogue", str(tmp_path / "c.csv")]) == 1
    assert "sans_ligne_catalogue" in capsys.readouterr().out


def test_detection_disposition_sans_split(tmp_path):
    (tmp_path / "images").mkdir()
    (tmp_path / "labels").mkdir()
    Image.new("RGB", (20, 30), "white").save(tmp_path / "images" / "DOC-0123456789abcdef.png")
    (tmp_path / "labels" / "DOC-0123456789abcdef.txt").write_text("1 0.5 0.5 0.2 0.1\n", encoding="utf-8")
    assert controler_detection(tmp_path, regex=r"^DOC-[0-9a-f]{16}$").valide
    (tmp_path / "labels" / "DOC-0123456789abcdef.txt").unlink()
    assert "label_manquant" in _codes(controler_detection(tmp_path, regex=r"^DOC-[0-9a-f]{16}$"))
