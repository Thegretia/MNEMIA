from sous_axe_1_4_extraction.extraire import paragraphe_resume
from sous_axe_1_4_extraction.normalisation import (
    normaliser_annee,
    normaliser_personnes,
    normaliser_resume,
    normaliser_theme,
)


def test_annee_de_soutenance() -> None:
    assert normaliser_annee("Année académique 2018-2019") == "2019"
    assert normaliser_annee("Soutenu publiquement en 2021") == "2021"
    assert normaliser_annee("Juillet") == ""
    assert normaliser_annee("Référence 120195") == ""


def test_personnes_sans_titre_ni_grade() -> None:
    brut = "Pr. MBALO Ana, Maître de Conférences\nDocteur KOLO Ben\nSous la direction de :"
    assert normaliser_personnes(brut) == ["MBALO Ana", "KOLO Ben"]


def test_theme_et_resume_sans_invention() -> None:
    assert normaliser_theme("Étude des\n  sols") == "Étude des sols"
    assert normaliser_resume(["Une phrase", "coupée."]) == "Une phrase coupée."


def test_paragraphe_resume() -> None:
    lignes = ["Résumé", "Premier morceau", "second morceau.", "Mots-clés : a, b"]
    assert paragraphe_resume(lignes) == ["Premier morceau", "second morceau."]
    assert paragraphe_resume(["Introduction", "texte"]) is None
