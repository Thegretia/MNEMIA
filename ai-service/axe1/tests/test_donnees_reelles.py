"""Inventaire, partage et évaluation des vrais mémoires, vérifiés sur des PDF fabriqués."""

import csv
import shutil
from pathlib import Path
from typing import Any

import pytest
from reportlab.pdfgen import canvas

from commun.config import Configuration, charger_configuration
from commun.fichiers_json import ecrire_json
from donnees_reelles import evaluation
from donnees_reelles.evaluation import OuvertureRefusee, evaluer, verifier_ouverture
from donnees_reelles.inventaire import (
    FICHIER_LIENS,
    Fiche,
    charger_liens,
    empreinte_lot,
    grouper,
    inventorier,
    lier_memoires,
    partager,
    texte_signature,
)


@pytest.fixture
def config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Configuration:
    monkeypatch.setenv("MNEMIA_AXE1_DONNEES", str(tmp_path / "donnees"))
    return charger_configuration()


def ecrire_pdf(chemin: Path, lignes: list[str]) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    page = canvas.Canvas(str(chemin))
    for rang, ligne in enumerate(lignes):
        page.drawString(72, 760 - 20 * rang, ligne)
    page.showPage()
    page.drawString(72, 760, "Page 2")
    page.save()


def test_inventaire_retire_copies_et_quasi_copies(tmp_path: Path, config: Configuration) -> None:
    source = tmp_path / "source"
    # Couvertures complètes : leur signature dépasse la longueur minimale de D14 (100 caractères).
    entete = ["Universite de Douala", "Ecole Nationale Superieure Polytechnique"]
    texte_a = [*entete, "Classification des courriers administratifs", "Memoire de Master", "Annee 2024"]
    texte_b = [*entete, "Detection de zones sur des couvertures", "Memoire de Master", "Annee 2023"]
    ecrire_pdf(source / "a.pdf", texte_a)
    shutil.copy(source / "a.pdf", source / "a - Copie.pdf")
    ecrire_pdf(source / "a_bis.pdf", [*texte_a[:4], "Annee 2024."])
    ecrire_pdf(source / "b.pdf", texte_b)
    resume = inventorier(source, tmp_path / "prive", config)
    assert resume["fichiers_pdf"] == 4
    assert resume["copies_exactes_retirees"] == 1
    assert resume["documents_retenus"] == 2
    with (tmp_path / "prive" / "manifeste_prive.csv").open(encoding="utf-8") as flux:
        lignes = list(csv.DictReader(flux))
    groupe_a = {ligne["groupe"] for ligne in lignes if ligne["fichier"].startswith("a")}
    assert len(groupe_a) == 1
    assert all(ligne["doc_id"].startswith("MNM-4") and "a.pdf" not in ligne["doc_id"] for ligne in lignes)
    assert (tmp_path / "prive" / "registre_identifiants.json").is_file()


def test_grouper_ignore_les_signatures_vides() -> None:
    fiches = [Fiche("MNM-400001", "x", "1", 1, signature=""), Fiche("MNM-400002", "y", "2", 1, signature="")]
    assert grouper(fiches, 0.05) == {"MNM-400001": "MNM-400001", "MNM-400002": "MNM-400002"}


def test_grouper_ignore_les_signatures_trop_courtes() -> None:
    """D14 : deux pages de dédicace presque identiques ne font pas de deux mémoires une quasi-copie."""
    courtes = [
        Fiche("MNM-400001", "x", "1", 1, signature="dedicace a ma famille i"),
        Fiche("MNM-400002", "y", "2", 1, signature="dedicace a ma famille"),
    ]
    assert grouper(courtes, 0.1, longueur_min=100) == {"MNM-400001": "MNM-400001", "MNM-400002": "MNM-400002"}
    longue = "memoire de master " * 10
    longues = [Fiche("MNM-400003", "x", "3", 1, signature=longue), Fiche("MNM-400004", "y", "4", 1, signature=longue + "i")]
    assert grouper(longues, 0.05, longueur_min=100)["MNM-400004"] == "MNM-400003"


def test_signature_prise_apres_une_page_de_dedicace(tmp_path: Path) -> None:
    """D14 : une page 1 trop courte cède la place à la première page assez longue."""
    chemin = tmp_path / "dedicace.pdf"
    page = canvas.Canvas(str(chemin))
    page.drawString(72, 760, "Dedicace a ma famille")
    page.showPage()
    for rang, ligne in enumerate(["Universite de Douala", "Ecole Nationale Superieure Polytechnique", "Memoire de Master", "Annee 2024"]):
        page.drawString(72, 760 - 20 * rang, ligne)
    page.save()
    assert texte_signature(chemin, "numerique", 150) == "dedicace a ma famille"
    assert texte_signature(chemin, "numerique", 150, longueur_min=60, pages_max=3).startswith("universite de douala")


def test_partage_garde_les_groupes_entiers_et_reproductible() -> None:
    groupes = {f"R{i}": f"R{i - i % 2}" for i in range(20)}
    types = {g: "scan" if int(g[1:]) % 4 == 0 else "numerique" for g in set(groupes.values())}
    premier = partager(groupes, types, 0.4, 7)
    assert premier == partager(groupes, types, 0.4, 7)
    for i in range(0, 20, 2):
        assert premier[f"R{i}"] == premier[f"R{i + 1}"]
    assert set(premier.values()) == {"developpement", "scelle"}


def test_lier_memoires_fusionne_couverture_et_corps(tmp_path: Path) -> None:
    groupes = {"MNM-400001": "MNM-400001", "MNM-400002": "MNM-400002", "MNM-400003": "MNM-400003", "MNM-400004": "MNM-400003"}
    chemin = tmp_path / FICHIER_LIENS
    chemin.write_text("memoire,doc_id\nM1,MNM-400002\nM1,MNM-400004\nM2,MNM-400001\nM2,MNM-499999\n", encoding="utf-8")
    memoires = lier_memoires(groupes, charger_liens(chemin))
    assert memoires["MNM-400002"] == memoires["MNM-400003"] == memoires["MNM-400004"] == "MNM-400002"
    assert memoires["MNM-400001"] == "MNM-400001"
    assert charger_liens(tmp_path / "absent.csv") == {}


def test_partage_ne_coupe_pas_un_memoire_relie() -> None:
    groupes = {f"MNM-4000{i:02d}": f"MNM-4000{i:02d}" for i in range(40)}
    liens = {f"M{i}": [f"MNM-4000{i:02d}", f"MNM-4000{i + 20:02d}"] for i in range(20)}
    memoires = lier_memoires(groupes, liens)
    types = {m: "numerique" for m in set(memoires.values())}
    parties = partager(memoires, types, 0.4, 20261216)
    for i in range(20):
        assert parties[f"MNM-4000{i:02d}"] == parties[f"MNM-4000{i + 20:02d}"]


def test_empreinte_lot_independante_de_l_ordre() -> None:
    assert empreinte_lot(["b", "a"]) == empreinte_lot(["a", "b"])
    assert empreinte_lot(["a"]) != empreinte_lot(["a", "b"])


def _prediction(label: str, champs: dict[str, Any] | None) -> dict[str, Any]:
    extraction = None if champs is None else {"champs": {c: {"valeur": v} for c, v in champs.items()}}
    return {"prediction": {"classification": {"label_predit": label}}, "extraction": extraction}


def test_evaluer_compte_un_memoire_manque_comme_champs_faux() -> None:
    champs = ["theme", "auteurs", "annee"]
    annotations = [
        {"doc_id": "R1", "est_memoire": "oui", "theme": "Titre", "auteurs": "A ; B", "annee": "2024"},
        {"doc_id": "R2", "est_memoire": "oui", "theme": "Autre titre", "auteurs": "C", "annee": "2023"},
        {"doc_id": "R3", "est_memoire": "non", "theme": "", "auteurs": "", "annee": ""},
    ]
    predictions = {
        "R1": _prediction("memoire", {"theme": "Titre", "auteurs": ["A", "B"], "annee": "2025"}),
        "R2": _prediction("autre", None),
        "R3": _prediction("memoire", {"theme": "", "auteurs": [], "annee": ""}),
    }
    resultat = evaluer(annotations, predictions, champs, 0)
    assert resultat["rappel"]["valeur"] == 0.5
    assert resultat["exactitude_globale"]["valeur"] == pytest.approx(2 / 6)
    assert resultat["exactitude_par_champ"]["annee"] == 0.0
    assert resultat["faux_positifs"] == {"nombre": 1, "sur": 1}


def _manifeste(prive: Path, sha: list[str]) -> None:
    prive.mkdir(parents=True, exist_ok=True)
    with (prive / "manifeste_prive.csv").open("w", newline="", encoding="utf-8") as flux:
        ecrivain = csv.DictWriter(flux, fieldnames=["sha256", "representant", "partie"])
        ecrivain.writeheader()
        for valeur in sha:
            ecrivain.writerow({"sha256": valeur, "representant": "oui", "partie": "scelle"})


def test_ouverture_du_lot_scelle_reel(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    publique = tmp_path / "publique"
    monkeypatch.setattr(evaluation, "SORTIE_PUBLIQUE", publique)
    prive = tmp_path / "prive"
    _manifeste(prive, ["s1", "s2"])
    with pytest.raises(OuvertureRefusee, match="nom"):
        verifier_ouverture(prive, "")
    with pytest.raises(OuvertureRefusee, match="publiée"):
        verifier_ouverture(prive, "Responsable")
    ecrire_json(publique / "inventaire.json", {"empreinte_lot_scelle_reel": empreinte_lot(["s1"])})
    with pytest.raises(OuvertureRefusee, match="ne correspond plus"):
        verifier_ouverture(prive, "Responsable")
    ecrire_json(publique / "inventaire.json", {"empreinte_lot_scelle_reel": empreinte_lot(["s1", "s2"])})
    verifier_ouverture(prive, "Responsable")
    ecrire_json(prive / "ouverture_scelle_reel.json", {})
    with pytest.raises(OuvertureRefusee, match="déjà"):
        verifier_ouverture(prive, "Responsable")


def test_apostrophes_et_point_final_confondus() -> None:
    from donnees_reelles.evaluation import forme_comparable

    assert forme_comparable("theme", "CAS D’UN OUTIL.") == forme_comparable("theme", "CAS D'UN OUTIL")
    assert forme_comparable("theme", "CAS D'UN OUTIL") != forme_comparable("theme", "CAS DUN OUTIL")
