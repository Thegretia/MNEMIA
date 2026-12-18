"""Étiquettes mémoire/autre du manifeste (sous-axe 1.1, tâche J1 de TSAGUE TIP Nydhelle)."""

from __future__ import annotations

import csv
import subprocess
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
ENRICHIR = RACINE / "sous_axe_1_1_corpus/manifeste/enrichir_manifeste.py"
APPORT = RACINE / "sous_axe_1_1_corpus/manifeste/preparer_apport_labels.py"


def lancer(*arguments: object) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, *map(str, arguments)], capture_output=True, text=True, check=False)


def ecrire(chemin: Path, lignes: list[dict[str, str]]) -> Path:
    with open(chemin, "w", newline="", encoding="utf-8") as flux:
        ecrivain = csv.DictWriter(flux, fieldnames=list(lignes[0]))
        ecrivain.writeheader()
        ecrivain.writerows(lignes)
    return chemin


def manifeste(tmp_path: Path) -> Path:
    base = {"etat_lecture": "ok", "anomalie": "", "nom_fichier": "x.pdf"}
    return ecrire(
        tmp_path / "manifest.csv",
        [
            {**base, "document_id": "DOC-0000000000000001", "chemin_relatif": "memoire/a.pdf"},
            {**base, "document_id": "DOC-0000000000000002", "chemin_relatif": "autre/b.pdf"},
            {**base, "document_id": "DOC-0000000000000001", "chemin_relatif": "autre/copie_de_a.pdf"},
            {**base, "document_id": "DOC-0000000000000003", "chemin_relatif": "c.pdf"},
            {
                **base,
                "document_id": "DOC-0000000000000004",
                "chemin_relatif": "memoire/vide.pdf",
                "etat_lecture": "illisible",
                "anomalie": "fichier_vide",
            },
        ],
    )


def test_apport_par_dossier_signale_sans_deviner(tmp_path: Path) -> None:
    resultat = lancer(
        APPORT, "--manifeste", manifeste(tmp_path), "--sortie", tmp_path / "apport.csv", "--source-kind", "synthetic", "--regle-dossier"
    )
    assert resultat.returncode == 1, "des points restent à traiter"
    with open(tmp_path / "apport.csv", newline="", encoding="utf-8") as flux:
        apport = {r["document_id"]: r["document_type"] for r in csv.DictReader(flux)}
    assert apport == {"DOC-0000000000000002": "autre"}, "copies contradictoires et document sans dossier exclus"
    assert "contradictoires" in resultat.stdout and "sans étiquette" in resultat.stdout and "non étiqueté" in resultat.stdout


def test_enrichir_init_puis_check(tmp_path: Path) -> None:
    source = ecrire(tmp_path / "m.csv", [{"document_id": f"DOC-{i:016d}", "chemin_relatif": f"{i}.pdf"} for i in range(4)])
    assert lancer(ENRICHIR, "init", "--in", source, "--out", tmp_path / "e.csv").returncode == 0
    with open(tmp_path / "e.csv", newline="", encoding="utf-8") as flux:
        lignes = list(csv.DictReader(flux))
    assert {r["autorise"] for r in lignes} == {"non"}, "par prudence, rien n'est autorisé sans décision"
    for i, r in enumerate(lignes):
        r.update(autorise="oui", source_kind="synthetic", source="genere", document_type="memoire" if i % 2 else "autre", annee="2024")
    ecrire(tmp_path / "e.csv", lignes)
    resultat = lancer(ENRICHIR, "check", "--in", tmp_path / "e.csv")
    assert resultat.returncode == 0 and "Manifest valide" in resultat.stdout
    lignes[0].update(document_type="incertain", annee="24")
    lignes[1]["source"] = "secretariat"
    ecrire(tmp_path / "e.csv", lignes)
    resultat = lancer(ENRICHIR, "check", "--in", tmp_path / "e.csv")
    assert resultat.returncode == 1
    assert "incertain sans motif" in resultat.stdout and "annee='24'" in resultat.stdout and "synthetic mais source" in resultat.stdout
