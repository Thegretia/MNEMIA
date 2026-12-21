"""Correspondance des classes mémoire/autre de bout en bout (tâche J2 de TCHAKOENG).

Une seule convention : chaque modèle rend P(memoire), la cible vaut 1 pour
« memoire » et 0 pour « autre », et la décision est « memoire » dès que le
score atteint le seuil. Ces tests vérifient que le contrat, le jeu d'entrée,
la branche image, l'index, les modèles et les fichiers publiés la suivent.
"""

from __future__ import annotations

import csv
import hashlib
import json

import numpy as np
import pytest

from commun.config import RACINE_AXE1
from commun.contrats import INDICE_LABEL, LABEL_POSITIF, LABELS, cible_label, label_predit

RESULTATS = RACINE_AXE1 / "resultats" / "1_2_classification"


def test_convention_du_contrat() -> None:
    assert set(INDICE_LABEL) == set(LABELS)
    assert INDICE_LABEL == {"autre": 0, "memoire": 1}
    assert LABEL_POSITIF == "memoire"


@pytest.mark.parametrize("label", ["incertain", "Memoire", "mémoire", "", "MEMOIRE"])
def test_label_hors_contrat_refuse(label: str) -> None:
    # Avant le 18/12, le jeu d'entrée rangeait silencieusement tout label inconnu dans « autre ».
    with pytest.raises(ValueError):
        cible_label(label)


def test_decision_au_seuil() -> None:
    assert label_predit(0.5, 0.5) == "memoire"
    assert label_predit(0.4999, 0.5) == "autre"


def test_branche_image_meme_ordre() -> None:
    pytest.importorskip("torchvision")
    from sous_axe_1_2_classification import branche_image_mobilenetv3 as branche

    assert [branche.CLASSES[i] for i in sorted(INDICE_LABEL.values())] == sorted(INDICE_LABEL, key=INDICE_LABEL.__getitem__)


def test_index_classifieur_labels_et_images() -> None:
    """Index publié (corpus de la chaîne) : labels du contrat, identifiants MNM, split cohérent avec le pli.
    Les images vivent sous MNEMIA_AXE1_DONNEES ; leur empreinte n'est comparée que si le corpus local est
    la même génération que celui de l'index (le rendu des pages diffère d'une machine à l'autre)."""
    from commun.config import charger_configuration
    from commun.corpus import MOTIF_DOC_ID

    with open(RESULTATS / "index_classifieur.csv", encoding="utf-8") as f:
        lignes = list(csv.DictReader(f))
    assert lignes
    for ligne in lignes:
        cible_label(ligne["label"])
        assert ligne["label"] in LABELS and MOTIF_DOC_ID.match(ligne["doc_id"])
        assert ligne["split"] == ("validation" if ligne["pli"] == "0" else "entrainement")
    config = charger_configuration()
    if not config.chemin("manifeste").is_file():
        return
    manifeste = json.loads(config.chemin("manifeste").read_text(encoding="utf-8"))
    empreintes = {d["doc_id"]: d["pages"][0]["sha256"] for d in manifeste["documents"]}
    if any(empreintes.get(ligne["doc_id"]) != ligne["sha256_image"] for ligne in lignes):
        pytest.skip("corpus local d'une autre génération que celui de l'index publié")
    for ligne in lignes:
        image = config.racine_donnees / ligne["image"]
        assert hashlib.sha256(image.read_bytes()).hexdigest() == ligne["sha256_image"]


@pytest.mark.parametrize("fichier", sorted(RESULTATS.glob("predictions_validation_*.json")), ids=lambda p: p.name)
def test_predictions_publiees_suivent_la_convention(fichier) -> None:
    contenu = json.loads(fichier.read_text(encoding="utf-8"))
    for document in contenu["documents"]:
        classification = document["classification"]
        assert classification["label_predit"] == label_predit(classification["score_fusion"], classification["seuil"])


def test_score_du_modele_oriente_vers_memoire() -> None:
    """Un modèle entraîné avec les cibles du contrat donne un score élevé aux mémoires."""
    from sous_axe_1_2_classification.modeles import ModeleTfidf

    exemples = ["mémoire de fin d'études présenté par", "mémoire de master encadreur", "rapport de stage entreprise", "projet tutoré"]
    textes = exemples * 3
    labels = ["memoire", "memoire", "autre", "autre"] * 3
    modele = ModeleTfidf({}, graine=0)
    modele.entrainer(np.zeros((len(textes), 1)), textes, np.array([cible_label(label) for label in labels]))
    scores = modele.predire(np.zeros((2, 1)), ["mémoire présenté par encadreur", "rapport de stage en entreprise"])
    assert label_predit(float(scores[0]), 0.5) == "memoire"
    assert label_predit(float(scores[1]), 0.5) == "autre"
