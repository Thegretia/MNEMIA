"""Sauvegarde et chargement des modèles de classification, avec contrôle SHA-256 avant tout chargement.

Les modèles scikit-learn sont sérialisés avec joblib (pickle) : un fichier
modifié pourrait exécuter du code au chargement. L'empreinte est donc
vérifiée contre le registre avant de lire le fichier.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import joblib
import torch

from commun.hachage import sha256_fichier
from sous_axe_1_2_classification.modeles import (
    MobileNetBinaire,
    Modele,
    ModeleGRU,
    ModeleMobileNet,
    ModeleMobileNetStandardiseAugmente,
    ModelePixels,
    ModeleTfidf,
    ReseauGRU,
    Tokeniseur,
)


class ErreurEmpreinte(RuntimeError):
    """Le fichier de poids ne correspond pas à l'empreinte publiée."""


def sauvegarder(modele: Modele, dossier: Path) -> dict[str, str]:
    """Écrit les fichiers du modèle et renvoie {nom de fichier : SHA-256}."""
    dossier.mkdir(parents=True, exist_ok=True)
    if isinstance(modele, ModeleGRU | ModeleMobileNet):
        fichiers = modele.sauvegarder(dossier)
    else:
        chemin = dossier / f"{modele.nom}.joblib"
        joblib.dump(modele.pipeline, chemin)  # type: ignore[attr-defined]
        fichiers = [chemin]
    return {f.name: sha256_fichier(f) for f in fichiers}


def verifier(dossier: Path, empreintes: dict[str, str]) -> None:
    for nom, attendu in empreintes.items():
        if sha256_fichier(dossier / nom) != attendu:
            raise ErreurEmpreinte(f"{nom} : empreinte différente du registre")


def charger(nom: str, parametres: dict[str, Any], dossier: Path, empreintes: dict[str, str]) -> Modele:
    verifier(dossier, empreintes)
    if nom == "gru":
        gru = ModeleGRU(parametres, 0)
        etat = json.loads((dossier / "gru_tokeniseur.json").read_text(encoding="utf-8"))
        gru.tokeniseur = Tokeniseur.depuis_etat(etat)
        gru.reseau = ReseauGRU(parametres["taille_vocabulaire"], parametres["dimension_plongement"], parametres["dimension_cachee"])
        gru.reseau.load_state_dict(torch.load(dossier / "gru.pt", weights_only=True))
        return gru
    if nom == "mobilenetv3_imagenet":
        from sous_axe_1_2_classification.transfert_imagenet import ModeleMobileNetTransfert

        return ModeleMobileNetTransfert(dossier)  # type: ignore[return-value]
    if nom in ("mobilenetv3", "mobilenetv3_std_aug"):
        cnn = ModeleMobileNet(parametres, 0) if nom == "mobilenetv3" else ModeleMobileNetStandardiseAugmente(parametres, 0)
        cnn.reseau = MobileNetBinaire()
        cnn.reseau.load_state_dict(torch.load(dossier / "mobilenetv3_small.pt", weights_only=True))
        return cnn
    if nom not in ("tfidf_lr", "pixels_lr"):
        raise KeyError(nom)
    classe: type[ModeleTfidf] | type[ModelePixels] = ModeleTfidf if nom == "tfidf_lr" else ModelePixels
    modele = classe(parametres, 0)
    modele.pipeline = joblib.load(dossier / f"{nom}.joblib")
    return modele
