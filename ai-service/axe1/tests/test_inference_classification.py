"""Wrapper d'inférence commun : modalités absentes et documents corrompus (tâche J2 de DJONTU)."""

from __future__ import annotations

from pathlib import Path

import pytest

from commun.contrats import valider
from sous_axe_1_2_classification.inference_classification import (
    AucuneModalite,
    ParametresDecision,
    decider,
    texte_exploitable,
    traiter_lot,
)

P = ParametresDecision(poids_image=0.3, seuil=0.5, seuil_image_seule=0.3, seuil_texte_seul=0.6)


def test_deux_modalites_fusionnees() -> None:
    bloc = decider(0.9, 0.2, P)
    assert bloc["modalites"] == ["image", "texte"]
    assert bloc["score_fusion"] == pytest.approx(0.3 * 0.9 + 0.7 * 0.2, abs=1e-4)
    assert bloc["seuil"] == 0.5 and bloc["label_predit"] == "autre"


def test_texte_absent_image_seule_avec_son_seuil() -> None:
    bloc = decider(0.35, None, P)
    assert bloc["modalites"] == ["image"] and bloc["score_texte"] is None
    assert bloc["score_fusion"] == 0.35 and bloc["seuil"] == 0.3 and bloc["label_predit"] == "memoire"


def test_image_absente_texte_seul() -> None:
    bloc = decider(None, 0.55, P)
    assert bloc["modalites"] == ["texte"] and bloc["score_cnn"] is None
    assert bloc["seuil"] == 0.6 and bloc["label_predit"] == "autre"
    sans_seuil_dedie = decider(None, 0.55, ParametresDecision(0.3, 0.5, 0.3))
    assert sans_seuil_dedie["seuil"] == 0.5 and sans_seuil_dedie["label_predit"] == "memoire"


def test_aucune_modalite() -> None:
    with pytest.raises(AucuneModalite):
        decider(None, None, P)


def test_quatre_decimales_et_contrat() -> None:
    bloc = decider(0.123456789, 0.987654321, P)
    assert all(len(str(bloc[c]).split(".")[1]) <= 4 for c in ("score_cnn", "score_texte", "score_fusion"))
    valider({"version_contrat": "1.0", "modeles": {}, "documents": [{"doc_id": "MNM-000001", "classification": bloc}]}, "predictions")


@pytest.mark.parametrize(
    ("texte", "attendu"), [(None, False), ("", False), ("   court   ", False), ("Mémoire de fin d'études en informatique", True)]
)
def test_texte_exploitable(texte: str | None, attendu: bool) -> None:
    assert texte_exploitable(texte) is attendu


def _pdf_valide(chemin: Path) -> Path:
    fitz = pytest.importorskip("fitz")
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), "Mémoire de fin d'études présenté par Awa Ngo")
    document.save(chemin)
    return chemin


def test_lot_continue_apres_un_pdf_corrompu(tmp_path: Path) -> None:
    from integration_recette.pipeline import detecter_type

    bons = [_pdf_valide(tmp_path / "MNM-000001.pdf"), _pdf_valide(tmp_path / "MNM-000003.pdf")]
    corrompu = tmp_path / "MNM-000002.pdf"
    corrompu.write_bytes(b"%PDF-1.7\n ceci n'est pas un PDF complet")
    vide = tmp_path / "MNM-000004.pdf"
    vide.write_bytes(b"")
    messages: list[str] = []

    resultats, erreurs = traiter_lot(
        [*bons, corrompu, vide], lambda doc_id, chemin: {"doc_id": doc_id, "type": detecter_type(chemin)}, messages.append
    )

    assert [r["doc_id"] for r in resultats] == ["MNM-000001", "MNM-000003"]
    assert all(r["type"] == "numerique" for r in resultats)
    assert [e["doc_id"] for e in erreurs] == ["MNM-000002", "MNM-000004"]
    assert all(e["erreur"] and e["fichier"].endswith(".pdf") for e in erreurs)
    assert len(messages) == 2


def test_lot_identifiants_de_la_chaine(tmp_path: Path) -> None:
    """Un nom sans identifiant est rejeté, sauf si un registre de documents réels le numérote."""
    from commun.corpus import RegistreIdentifiants

    sans_id = _pdf_valide(tmp_path / "memoire depose.pdf")
    avec_id = _pdf_valide(tmp_path / "MNM-000001.pdf")
    resultats, erreurs = traiter_lot([sans_id, avec_id], lambda doc_id, chemin: {"doc_id": doc_id})
    assert [r["doc_id"] for r in resultats] == ["MNM-000001"]
    assert erreurs[0]["fichier"] == "memoire depose.pdf" and erreurs[0]["erreur"] == "IdentifiantHorsContrat"
    resultats, erreurs = traiter_lot([sans_id, avec_id], lambda doc_id, chemin: {"doc_id": doc_id}, registre=RegistreIdentifiants(None))
    assert sorted(r["doc_id"] for r in resultats) == ["MNM-000001", "MNM-400001"] and not erreurs
