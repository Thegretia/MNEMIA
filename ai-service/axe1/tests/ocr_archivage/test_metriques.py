from sous_axe_1_4_extraction.ocr_archivage.metriques import (
    ErreurDocument,
    comparer_par_paires,
    distance_edition,
    erreur_caracteres,
    erreur_mots,
    normaliser_texte,
    taux_global_avec_intervalle,
)


def test_distance_edition_cas_classique() -> None:
    assert distance_edition(list("kitten"), list("sitting")) == 3


def test_erreur_caracteres_une_insertion() -> None:
    assert erreur_caracteres("chat", "chats").taux == 0.25


def test_erreur_mots_une_substitution_sur_quatre() -> None:
    assert erreur_mots("le petit chat dort", "le petit chien dort").taux == 0.25


def test_normalisation_ignore_les_espaces_multiples() -> None:
    assert normaliser_texte("  a \n b\t c ") == "a b c"


def test_intervalle_reproductible_et_encadrant() -> None:
    erreurs = [ErreurDocument(e, 100) for e in (2, 5, 1, 8, 3, 4, 6, 2)]
    premier = taux_global_avec_intervalle(erreurs, 500, 0.95, graine=1)
    second = taux_global_avec_intervalle(erreurs, 500, 0.95, graine=1)
    assert premier == second
    assert premier.borne_basse <= premier.taux <= premier.borne_haute
    assert premier.nombre_documents == 8


def test_comparaison_identique_donne_p_egal_un() -> None:
    assert comparer_par_paires([0.1, 0.2, 0.3], [0.1, 0.2, 0.3]) == 1.0


def test_comparaison_systematiquement_meilleure_donne_p_faible() -> None:
    meilleur = [0.05, 0.06, 0.04, 0.07, 0.05, 0.06, 0.05, 0.04]
    moins_bon = [0.20, 0.25, 0.18, 0.30, 0.22, 0.24, 0.21, 0.19]
    assert comparer_par_paires(meilleur, moins_bon) < 0.05
