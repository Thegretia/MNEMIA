"""Kit d'annotation : répartition en lots et contrôle des boîtes (sous-axe 1.1, tâche J1 de KONO TCHOUMBA Jordan)."""

from __future__ import annotations

import csv
import subprocess
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
LOTS = RACINE / "sous_axe_1_1_corpus/annotation/lots.py"
CONTROLE = RACINE / "sous_axe_1_1_corpus/annotation/controle.py"
A11 = {"HALIMATOU", "MENEHENOUE", "KWARISSA", "TSAGUE", "DASSI", "KONO"}


def lancer(*arguments: object) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, *map(str, arguments)], capture_output=True, text=True, check=False)


def manifeste(chemin: Path, splits: list[str]) -> Path:
    with open(chemin, "w", newline="", encoding="utf-8") as flux:
        ecrivain = csv.writer(flux)
        ecrivain.writerow(["document_id", "nom_fichier", "etat_lecture", "split"])
        for i, split in enumerate(splits):
            ecrivain.writerow([f"MNM-{702001 + i}", f"{i}.png", "ok", split])
        ecrivain.writerow(["MNM-702001", "copie.png", "ok", splits[0]])
        ecrivain.writerow(["MNM-702999", "vide.png", "illisible", "train"])
        ecrivain.writerow(["DOC-0123456789abcdef", "ancien.png", "ok", "train"])
    return chemin


def test_lots_refuse_un_split_vide(tmp_path: Path) -> None:
    resultat = lancer(LOTS, manifeste(tmp_path / "m.csv", ["train", ""]), tmp_path / "registre.csv")
    assert resultat.returncode != 0 and "ARRET" in resultat.stderr


def test_lots_reserve_le_test_a_1_1_et_double_10_pourcent(tmp_path: Path) -> None:
    splits = ["train"] * 14 + ["val"] * 3 + ["test"] * 3
    resultat = lancer(LOTS, manifeste(tmp_path / "m.csv", splits), tmp_path / "registre.csv")
    assert resultat.returncode == 0, resultat.stderr
    with open(tmp_path / "registre.csv", newline="", encoding="utf-8") as flux:
        registre = list(csv.DictReader(flux))
    assert len(registre) == 20
    assert all(r["annotateur"] in A11 for r in registre if r["split"] == "test")
    assert sum(1 for r in registre if r["verificateur"]) == 2
    assert all(r["verificateur"] != r["annotateur"] for r in registre if r["verificateur"])
    with open(tmp_path / "registre_exclus.csv", newline="", encoding="utf-8") as flux:
        assert sorted(r["motif"] for r in csv.DictReader(flux)) == ["doublon", "identifiant_hors_contrat", "illisible"]


def ecrire_labels(dossier: Path, contenus: dict[str, str]) -> Path:
    dossier.mkdir(parents=True, exist_ok=True)
    for nom, texte in contenus.items():
        (dossier / nom).write_text(texte, encoding="utf-8")
    return dossier


def test_controle_iou(tmp_path: Path) -> None:
    reference = ecrire_labels(tmp_path / "ref", {"p1.txt": "0 0.5 0.2 0.6 0.05\n1 0.5 0.6 0.3 0.04\n"})
    identique = ecrire_labels(tmp_path / "a", {"p1.txt": "0 0.5 0.2 0.6 0.05\n1 0.5 0.6 0.3 0.04\n"})
    resultat = lancer(CONTROLE, identique, reference)
    assert resultat.returncode == 0 and "à corriger : 0" in resultat.stdout
    decale = ecrire_labels(tmp_path / "b", {"p1.txt": "0 0.5 0.2 0.6 0.05\n1 0.6 0.6 0.3 0.04\n"})
    resultat = lancer(CONTROLE, decale, reference)
    assert "classe 1 IoU=" in resultat.stdout and "à corriger : 1" in resultat.stdout


def test_controle_fichier_invalide_ne_bloque_pas_le_lot(tmp_path: Path) -> None:
    reference = ecrire_labels(tmp_path / "ref", {"p1.txt": "0 0.5 0.2 0.6 0.05\n", "p2.txt": "2 0.5 0.8 0.2 0.04\n"})
    annotateur = ecrire_labels(tmp_path / "a", {"p1.txt": "7 0.5 0.2 0.6 0.05\n", "p2.txt": "2 0.5 0.8 0.2 0.04\n"})
    resultat = lancer(CONTROLE, annotateur, reference)
    assert resultat.returncode == 1 and "INVALIDE ignoré" in resultat.stdout and "Pages comparées : 1" in resultat.stdout


def test_renommage_des_anciens_noms_du_lot60b(tmp_path: Path) -> None:
    src = ecrire_labels(
        tmp_path / "src",
        {"SYN-MEM-0007_SCAN.txt": "0 0.5 0.5 0.1 0.1\n", "SYN-MEM-0008.txt": "", "DOC-0123456789abcdef_p1.txt": "", "inconnu.txt": ""},
    )
    index = tmp_path / "pages_index.csv"
    index.write_text("document_id,id_synthetique,page,image\nDOC-0123456789abcdef,SYN-MEM-0009,1,x.png\n", encoding="utf-8")
    resultat = lancer(
        RACINE / "sous_axe_1_1_corpus/annotation/renommer_vers_doc_id.py",
        "--lot",
        "lot60b",
        "--src",
        src,
        "--out",
        tmp_path / "out",
        "--index",
        index,
    )
    assert resultat.returncode == 1 and "inconnu.txt" in resultat.stdout
    noms = {p.name for p in (tmp_path / "out").iterdir()}
    assert {"MNM-702007_p1.txt", "MNM-202008_p1.txt", "MNM-702009_p1.txt"} <= noms
