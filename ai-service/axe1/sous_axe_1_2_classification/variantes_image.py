"""Comparaison de variantes de prétraitement et d'augmentation pour la branche image (tâche J2 de TCHATCHOUANG).

Même réseau que la chaîne (MobileNetV3-Small, une sortie), mêmes vignettes de
couverture (192 x 136, niveaux de gris, cache ``couvertures.npz``), mêmes cinq
plis groupés. Seule la variante change :

- ``reference`` : réglage de la chaîne (14 époques, taux 0,002) ;
- ``epoques_40`` : 40 époques (le réseau est-il sous-entraîné ?) ;
- ``augmentation`` : 40 époques avec décalage de ± 4 pixels, contraste et luminosité ± 15 %, bruit gaussien ;
- ``standardisation`` : 40 époques, chaque vignette ramenée à moyenne 0 et écart-type 1 ;
- ``binarisation`` : 40 époques sur des vignettes binarisées par Otsu ;
- ``standardisation_augmentation`` : les deux meilleures variantes combinées ;
- ``imagenet_gele`` (si ``--poids-imagenet`` donne un fichier de poids torchvision
  de MobileNetV3-Small) : extracteur ImageNet gelé, seule la tête est entraînée.

La ligne de base ``pixels_lr`` (régression logistique sur pixels, 0,856 d'AUC)
sert de repère. Chaque variante est comparée à ``reference`` par le test t
corrigé de Nadeau et Bengio sur les AUC des plis.

Usage : ``python -m sous_axe_1_2_classification.variantes_image [--variantes ...] [--poids-imagenet fichier.pth]``
"""

from __future__ import annotations

import argparse
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import torch
from sklearn.metrics import roc_auc_score
from torch import nn

from commun.config import charger_configuration
from commun.fichiers_json import ecrire_json
from commun.graines import fixer_graines
from commun.statistiques import resumer, t_corrige_nadeau_bengio
from sous_axe_1_2_classification.donnees import charger_jeu
from sous_axe_1_2_classification.experiences import DOSSIER
from sous_axe_1_2_classification.modeles import MobileNetBinaire, ModelePixels, _inferer

FICHIER_VARIANTES = DOSSIER / "variantes_image.json"


def tenseur(images: np.ndarray) -> torch.Tensor:
    t = torch.tensor(images, dtype=torch.float32).div_(255.0).sub_(0.5).div_(0.25)
    return t.unsqueeze(1).expand(-1, 3, -1, -1).contiguous()


def standardiser(images: np.ndarray) -> np.ndarray:
    x = images.astype(np.float32)
    moyenne = x.mean(axis=(1, 2), keepdims=True)
    ecart = x.std(axis=(1, 2), keepdims=True) + 1e-6
    return np.clip(128 + 32 * (x - moyenne) / ecart, 0, 255).astype(np.uint8)


def binariser(images: np.ndarray) -> np.ndarray:
    return np.stack([cv2.threshold(i, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1] for i in images])


def augmenter(lot: torch.Tensor, generateur: torch.Generator) -> torch.Tensor:
    """Décalage entier, contraste, luminosité et bruit : transformations qui gardent le texte lisible."""
    n = lot.shape[0]
    dx, dy = (int(v) for v in torch.randint(-4, 5, (2,), generator=generateur))
    lot = torch.roll(lot, shifts=(dy, dx), dims=(2, 3))
    contraste = 1 + (torch.rand(n, 1, 1, 1, generator=generateur) - 0.5) * 0.3
    luminosite = (torch.rand(n, 1, 1, 1, generator=generateur) - 0.5) * 0.3
    bruit = torch.randn(lot.shape, generator=generateur) * 0.05
    return lot * contraste + luminosite + bruit


@dataclass
class Variante:
    nom: str
    epoques: int = 40
    taux: float = 0.002
    pretraiter: Callable[[np.ndarray], np.ndarray] = field(default=lambda x: x)
    augmentation: bool = False
    gele_imagenet: bool = False


def creer_reseau(variante: Variante, poids_imagenet: Path | None) -> MobileNetBinaire:
    reseau = MobileNetBinaire()
    if variante.gele_imagenet:
        if poids_imagenet is None:
            raise ValueError("variante imagenet_gele sans --poids-imagenet")
        etat = torch.load(poids_imagenet, map_location="cpu", weights_only=True)
        caracteristiques = {k.removeprefix("features."): v for k, v in etat.items() if k.startswith("features.")}
        reseau.interne.features.load_state_dict(caracteristiques)
        for parametre in reseau.interne.features.parameters():
            parametre.requires_grad_(False)
    return reseau


def entrainer(reseau: MobileNetBinaire, x: torch.Tensor, y: np.ndarray, variante: Variante, lot: int, graine: int) -> None:
    generateur = torch.Generator().manual_seed(graine)
    parametres = [p for p in reseau.parameters() if p.requires_grad]
    optimiseur = torch.optim.AdamW(parametres, lr=variante.taux, weight_decay=1e-4)
    perte = nn.BCEWithLogitsLoss()
    cibles = torch.tensor(y, dtype=torch.float32)
    reseau.train()
    if variante.gele_imagenet:
        reseau.interne.features.eval()  # statistiques de normalisation ImageNet conservées
    for _ in range(variante.epoques):
        ordre = torch.randperm(len(cibles), generator=generateur)
        for debut in range(0, len(ordre), lot):
            indices = ordre[debut : debut + lot]
            if len(indices) < 2:
                continue
            entree = x[indices]
            if variante.augmentation:
                entree = augmenter(entree, generateur)
            optimiseur.zero_grad()
            valeur = perte(reseau(entree), cibles[indices])
            valeur.backward()
            optimiseur.step()


def variantes_disponibles(poids_imagenet: Path | None) -> dict[str, Variante]:
    variantes = {
        "reference": Variante("reference", epoques=14),
        "epoques_40": Variante("epoques_40"),
        "augmentation": Variante("augmentation", augmentation=True),
        "standardisation": Variante("standardisation", pretraiter=standardiser),
        "binarisation": Variante("binarisation", pretraiter=binariser),
        "standardisation_augmentation": Variante("standardisation_augmentation", pretraiter=standardiser, augmentation=True),
    }
    if poids_imagenet is not None:
        variantes["imagenet_gele"] = Variante("imagenet_gele", epoques=20, taux=0.001, gele_imagenet=True)
    return variantes


def evaluer(
    variante: Variante, images: np.ndarray, y: np.ndarray, plis: np.ndarray, lot: int, graine: int, poids_imagenet: Path | None
) -> dict[str, Any]:
    x = tenseur(variante.pretraiter(images))
    auc, durees = {}, []
    for pli in sorted(np.unique(plis).tolist()):
        entr, val = plis != pli, plis == pli
        fixer_graines(graine)
        reseau = creer_reseau(variante, poids_imagenet)
        debut = time.perf_counter()
        entrainer(reseau, x[torch.from_numpy(entr)], y[entr], variante, lot, graine)
        durees.append(time.perf_counter() - debut)
        auc[str(pli)] = float(roc_auc_score(y[val], _inferer(reseau, x[torch.from_numpy(val)])))
    return {"auc_par_pli": auc, "auc": resumer(list(auc.values())).__dict__, "duree_entrainement_s_moyenne": float(np.mean(durees))}


def ligne_de_base_pixels(images: np.ndarray, y: np.ndarray, plis: np.ndarray, graine: int) -> dict[str, Any]:
    auc = {}
    for pli in sorted(np.unique(plis).tolist()):
        modele = ModelePixels({}, graine)
        modele.entrainer(images[plis != pli], [], y[plis != pli])
        auc[str(pli)] = float(roc_auc_score(y[plis == pli], modele.predire(images[plis == pli], [])))
    return {"auc_par_pli": auc, "auc": resumer(list(auc.values())).__dict__}


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("--variantes", nargs="*", help="sous-ensemble à lancer (défaut : toutes)")
    analyseur.add_argument("--poids-imagenet", type=Path, help="poids torchvision de mobilenet_v3_small (IMAGENET1K_V1)")
    analyseur.add_argument("--fils", type=int, default=2)
    arguments = analyseur.parse_args()
    torch.set_num_threads(arguments.fils)
    config = charger_configuration()
    parametres = config.section("classification")
    graine = parametres["graines"][0]
    jeu = charger_jeu(config)
    disponibles = variantes_disponibles(arguments.poids_imagenet)
    choisies = arguments.variantes or list(disponibles)
    resultats: dict[str, Any] = {
        "graine": graine,
        "plis": 5,
        "documents": len(jeu.y),
        "pixels_lr": ligne_de_base_pixels(jeu.images, jeu.y, jeu.plis, graine),
    }
    if FICHIER_VARIANTES.exists():  # reprise : on garde les variantes déjà mesurées
        from commun.fichiers_json import lire_json

        resultats = lire_json(FICHIER_VARIANTES) | {k: v for k, v in resultats.items() if k != "variantes"}
    resultats.setdefault("variantes", {})
    for nom in choisies:
        resultats["variantes"][nom] = evaluer(
            disponibles[nom], jeu.images, jeu.y, jeu.plis, parametres["lot"], graine, arguments.poids_imagenet
        )
        print(f"{nom:16s} AUC {resultats['variantes'][nom]['auc']['moyenne']:.3f}", flush=True)
        ecrire_json(FICHIER_VARIANTES, resultats)
    reference = resultats["variantes"].get("reference")
    if reference:
        n_val = round(len(jeu.y) / 5)
        for nom, bloc in resultats["variantes"].items():
            if nom != "reference":
                differences = [bloc["auc_par_pli"][p] - reference["auc_par_pli"][p] for p in reference["auc_par_pli"]]
                t, p = t_corrige_nadeau_bengio(differences, len(jeu.y) - n_val, n_val)
                bloc["contre_reference"] = {"difference_moyenne": float(np.mean(differences)), "t": t, "p": p}
    ecrire_json(FICHIER_VARIANTES, resultats)


if __name__ == "__main__":
    main()
