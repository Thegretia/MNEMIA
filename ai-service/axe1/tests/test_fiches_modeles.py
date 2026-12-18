"""Les fiches se construisent à partir des résultats commités, sans valeur manquante."""

from integration_recette.fiches_modeles import fiches


def test_fiches_completes_et_empreintes_presentes() -> None:
    sorties = fiches("v0.5.0")
    assert set(sorties) == {
        "classification_tfidf_lr.md",
        "classification_pixels_lr.md",
        "detection_heuristique.md",
        "extraction_tesseract.md",
        "chaine_complete.md",
    }
    assert "SHA-256" in sorties["classification_tfidf_lr.md"]
    assert all("nan" not in texte for texte in sorties.values())
