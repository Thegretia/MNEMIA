"""Branche image MobileNetV3-Large préentraînée sur ImageNet, au format des modèles de la chaîne.

Le réglage est celui mesuré en validation croisée (``branche_image_mobilenetv3.py cv``),
fixé avant les mesures : vignette portrait 320 x 224, deux derniers blocs dégelés,
21 époques, taux d'apprentissage 3 x 10^-4, sans augmentation. L'entraînement final
reprend exactement ce calcul sur tout le développement : sorties du tronc gelé calculées
une fois, puis entraînement des blocs dégelés et de la tête.

Le modèle lit l'image de la page (chemin), pas la vignette en niveaux de gris des
autres branches : ``predire_chemins`` est l'entrée utilisée par le pipeline.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import torch
from torch import nn

from sous_axe_1_2_classification import branche_image_mobilenetv3 as bim

NOM = "mobilenetv3_imagenet"
FICHIER_POIDS = bim.WEIGHTS_FILE
FICHIER_CONFIG = bim.CONFIG_FILE
REGLAGE: dict[str, Any] = {"img_size": list(bim.IMG_PORTRAIT), "unfreeze_last": 2, "lr": 3e-4, "epochs": 21, "batch_size": 16}


def assembler(partie: nn.Module, unfreeze_last: int) -> nn.Module:
    """Modèle complet : tronc ImageNet gelé, puis blocs dégelés et tête entraînés."""
    modele: Any = bim.build_model(True, unfreeze_last)
    entrainee: Any = partie
    n = len(modele.features)
    if unfreeze_last > 0:
        for k, bloc in enumerate(entrainee.blocs):
            modele.features[n - unfreeze_last + k] = bloc
    modele.classifier = entrainee.classifier
    resultat: nn.Module = modele.eval()
    return resultat


def entrainer(lignes: list[dict[str, Any]], dossier: Path, graine: int, reglage: dict[str, Any] = REGLAGE) -> dict[str, str]:
    """Entraîne sur ``lignes`` (doc_id, label, path) et écrit les poids et la configuration ; renvoie les empreintes."""
    from commun.hachage import sha256_fichier

    u = int(reglage["unfreeze_last"])
    taille = tuple(reglage["img_size"])
    sorties = bim.trunk_features(lignes, taille, u, pretrained=True, batch_size=reglage["batch_size"])
    base = {k: v for k, v in bim.build_model(True, u).state_dict().items() if not k.startswith("classifier.3.")}
    y = torch.tensor([float(r["label"] == "memoire") for r in lignes])
    partie = bim._entrainer_tete(sorties, y, base, u, reglage["epochs"], reglage["lr"], graine, reglage["batch_size"], True)
    modele = assembler(partie, u)
    dossier.mkdir(parents=True, exist_ok=True)
    torch.save(modele.state_dict(), dossier / FICHIER_POIDS)
    configuration = {
        "architecture": "mobilenet_v3_large",
        "init_weights": "torchvision MobileNet_V3_Large_Weights.DEFAULT (ImageNet)",
        "img_size": list(taille),
        "mean": bim.MEAN,
        "std": bim.STD,
        "graine": graine,
        "n_entrainement": len(lignes),
        "torch": torch.__version__,
        **{k: v for k, v in reglage.items() if k != "img_size"},
    }
    (dossier / FICHIER_CONFIG).write_text(json.dumps(configuration, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {f.name: sha256_fichier(f) for f in (dossier / FICHIER_POIDS, dossier / FICHIER_CONFIG)}


class ModeleMobileNetTransfert:
    """Branche image chargée depuis un dossier de poids vérifié par ``persistance.charger``."""

    nom = NOM

    def __init__(self, dossier: Path) -> None:
        self.dossier = dossier

    def entrainer(self, images: np.ndarray, textes: list[str], y: np.ndarray) -> None:
        raise NotImplementedError("entraînement par transfert_imagenet.entrainer, sur les chemins des pages")

    def predire(self, images: np.ndarray, textes: list[str]) -> np.ndarray:
        raise NotImplementedError("ce modèle lit l'image de la page : utiliser predire_chemins")

    def predire_chemins(self, chemins: list[Path]) -> np.ndarray:
        """Probabilité « mémoire » par page ; NaN pour une image illisible, qui laisse la décision au texte."""
        scores = bim.predict_batch([str(c) for c in chemins], self.dossier)
        return np.array([np.nan if s is None else s for s in scores], dtype=float)
