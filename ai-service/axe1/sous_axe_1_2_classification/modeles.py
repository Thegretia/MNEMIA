"""Modèles candidats de la classification mémoire/autre, derrière une interface commune.

Chaque modèle expose ``entrainer(images, textes, y)`` et ``predire(images, textes)``
qui renvoie la probabilité de la classe mémoire. Les deux lignes de base
(régressions logistiques) servent de référence aux modèles imposés par le plan.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol

import numpy as np
import torch
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from torch import nn
from torchvision.models import mobilenet_v3_small

from commun.graines import fixer_graines
from sous_axe_1_2_classification.normalisation_gru import nettoyer_texte_gru

JETON_VIDE = 0
JETON_INCONNU = 1


class Modele(Protocol):
    nom: str
    modalite: str

    def entrainer(self, images: np.ndarray, textes: list[str], y: np.ndarray) -> None: ...

    def predire(self, images: np.ndarray, textes: list[str]) -> np.ndarray: ...


def normaliser_texte(texte: str | None) -> str:
    """Nettoyage conservateur : NFC, minuscules, ponctuation retirée ; les accents et les mots sont conservés.

    Passe d'abord par ``nettoyer_texte_gru`` (règles de DONTSAGUE) : sans elle, la ligature « ﬁ »
    disparaissait (« ﬁn » devenait « n ») et un trait d'union conditionnel coupait « mé­moire » en
    deux mots (tests de robustesse du 18/12, tâche J2 de MATOUKAM).
    """
    texte = unicodedata.normalize("NFC", nettoyer_texte_gru(texte)).lower()
    return " ".join(re.findall(r"[0-9a-zà-öø-ÿœæ]+", texte))


class Tokeniseur:
    """Vocabulaire de mots construit sur l'entraînement uniquement."""

    def __init__(self, taille: int, frequence_min: int = 2) -> None:
        self.taille = taille
        self.frequence_min = frequence_min
        self.index: dict[str, int] = {}

    def ajuster(self, textes: list[str]) -> Tokeniseur:
        compte = Counter(mot for t in textes for mot in normaliser_texte(t).split())
        frequents = [m for m, n in compte.most_common(self.taille - 2) if n >= self.frequence_min]
        self.index = {m: i + 2 for i, m in enumerate(frequents)}
        return self

    def encoder(self, textes: list[str], longueur: int) -> np.ndarray:
        sortie = np.full((len(textes), longueur), JETON_VIDE, dtype=np.int64)
        for i, texte in enumerate(textes):
            ids = [self.index.get(m, JETON_INCONNU) for m in normaliser_texte(texte).split()][:longueur]
            sortie[i, : len(ids)] = ids
        return sortie

    def etat(self) -> dict[str, Any]:
        return {"taille": self.taille, "frequence_min": self.frequence_min, "index": self.index}

    @staticmethod
    def depuis_etat(etat: dict[str, Any]) -> Tokeniseur:
        tokeniseur = Tokeniseur(etat["taille"], etat["frequence_min"])
        tokeniseur.index = dict(etat["index"])
        return tokeniseur


class ReseauGRU(nn.Module):
    """Plongement, GRU bidirectionnel à une couche, max-pooling temporel masqué, couche linéaire."""

    def __init__(self, vocabulaire: int, plongement: int, cachee: int) -> None:
        super().__init__()
        self.plongement = nn.Embedding(vocabulaire, plongement, padding_idx=JETON_VIDE)
        self.gru = nn.GRU(plongement, cachee, batch_first=True, bidirectional=True)
        self.sortie = nn.Linear(2 * cachee, 1)

    def forward(self, jetons: torch.Tensor) -> torch.Tensor:
        etats, _ = self.gru(self.plongement(jetons))
        masque = (jetons != JETON_VIDE).unsqueeze(-1)
        etats = etats.masked_fill(~masque, -1e4)
        return self.sortie(etats.max(dim=1).values).squeeze(-1)


Transformation = Callable[[torch.Tensor, torch.Generator], torch.Tensor]


def _boucle(
    reseau: nn.Module,
    entrees: torch.Tensor,
    y: np.ndarray,
    epoques: int,
    lot: int,
    taux: float,
    graine: int,
    transformer: Transformation | None = None,
) -> None:
    generateur = torch.Generator().manual_seed(graine)
    optimiseur = torch.optim.AdamW(reseau.parameters(), lr=taux, weight_decay=1e-4)
    perte = nn.BCEWithLogitsLoss()
    cibles = torch.tensor(y, dtype=torch.float32)
    reseau.train()
    for _ in range(epoques):
        ordre = torch.randperm(len(cibles), generator=generateur)
        for debut in range(0, len(ordre), lot):
            indices = ordre[debut : debut + lot]
            if len(indices) < 2:
                continue
            entree = entrees[indices] if transformer is None else transformer(entrees[indices], generateur)
            optimiseur.zero_grad()
            valeur = perte(reseau(entree), cibles[indices])
            valeur.backward()
            optimiseur.step()


@torch.no_grad()
def _inferer(reseau: nn.Module, entrees: torch.Tensor, lot: int = 64) -> np.ndarray:
    reseau.eval()
    sorties = [torch.sigmoid(reseau(entrees[i : i + lot])) for i in range(0, len(entrees), lot)]
    return torch.cat(sorties).numpy() if sorties else np.zeros(0)


class ModeleGRU:
    nom = "gru"
    modalite = "texte"

    def __init__(self, parametres: dict[str, Any], graine: int) -> None:
        self.p = parametres
        self.graine = graine
        self.tokeniseur = Tokeniseur(parametres["taille_vocabulaire"])
        self.reseau: ReseauGRU | None = None

    def entrainer(self, images: np.ndarray, textes: list[str], y: np.ndarray) -> None:
        fixer_graines(self.graine)
        self.tokeniseur.ajuster(textes)
        self.reseau = ReseauGRU(self.p["taille_vocabulaire"], self.p["dimension_plongement"], self.p["dimension_cachee"])
        jetons = torch.tensor(self.tokeniseur.encoder(textes, self.p["longueur_sequence"]))
        _boucle(self.reseau, jetons, y, self.p["epoques_gru"], self.p["lot"], self.p["taux_apprentissage_gru"], self.graine)

    def predire(self, images: np.ndarray, textes: list[str]) -> np.ndarray:
        assert self.reseau is not None
        return _inferer(self.reseau, torch.tensor(self.tokeniseur.encoder(textes, self.p["longueur_sequence"])))

    def sauvegarder(self, dossier: Path) -> list[Path]:
        assert self.reseau is not None
        dossier.mkdir(parents=True, exist_ok=True)
        poids = dossier / "gru.pt"
        torch.save(self.reseau.state_dict(), poids)
        tok = dossier / "gru_tokeniseur.json"
        tok.write_text(json.dumps(self.tokeniseur.etat(), ensure_ascii=False), encoding="utf-8")
        return [poids, tok]


def _tenseur_images(images: np.ndarray) -> torch.Tensor:
    """Niveaux de gris uint8 vers tenseur normalisé à trois canaux identiques."""
    t = torch.tensor(images, dtype=torch.float32).div_(255.0).sub_(0.5).div_(0.25)
    return t.unsqueeze(1).expand(-1, 3, -1, -1).contiguous()


def standardiser_images(images: np.ndarray) -> np.ndarray:
    """Chaque vignette ramenée à une moyenne de 128 et un écart-type de 32 (variante retenue le 18/12, variantes_image.md)."""
    x = images.astype(np.float32)
    moyenne = x.mean(axis=(1, 2), keepdims=True)
    ecart = x.std(axis=(1, 2), keepdims=True) + 1e-6
    return np.clip(128 + 32 * (x - moyenne) / ecart, 0, 255).astype(np.uint8)


def augmenter_lot(lot: torch.Tensor, generateur: torch.Generator) -> torch.Tensor:
    """Décalage de ± 4 pixels, contraste et luminosité ± 15 %, bruit gaussien : le texte reste lisible."""
    n = lot.shape[0]
    dx, dy = (int(v) for v in torch.randint(-4, 5, (2,), generator=generateur))
    lot = torch.roll(lot, shifts=(dy, dx), dims=(2, 3))
    contraste = 1 + (torch.rand(n, 1, 1, 1, generator=generateur) - 0.5) * 0.3
    luminosite = (torch.rand(n, 1, 1, 1, generator=generateur) - 0.5) * 0.3
    bruit = torch.randn(lot.shape, generator=generateur) * 0.05
    return lot * contraste + luminosite + bruit


class MobileNetBinaire(nn.Module):
    """MobileNetV3-Small à une sortie (logit de la classe mémoire)."""

    def __init__(self) -> None:
        super().__init__()
        self.interne = mobilenet_v3_small(weights=None, num_classes=1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.interne(x).squeeze(-1)


class ModeleMobileNet:
    """MobileNetV3-Small de torchvision, initialisé aléatoirement (poids ImageNet inaccessibles, voir fiche)."""

    nom = "mobilenetv3"
    modalite = "image"

    def __init__(self, parametres: dict[str, Any], graine: int) -> None:
        self.p = parametres
        self.graine = graine
        self.reseau: nn.Module | None = None

    def entrainer(self, images: np.ndarray, textes: list[str], y: np.ndarray) -> None:
        fixer_graines(self.graine)
        self.reseau = MobileNetBinaire()
        _boucle(
            self.reseau, _tenseur_images(images), y, self.p["epoques_cnn"], self.p["lot"], self.p["taux_apprentissage_cnn"], self.graine
        )

    def predire(self, images: np.ndarray, textes: list[str]) -> np.ndarray:
        assert self.reseau is not None
        return _inferer(self.reseau, _tenseur_images(images))

    def sauvegarder(self, dossier: Path) -> list[Path]:
        assert self.reseau is not None
        dossier.mkdir(parents=True, exist_ok=True)
        poids = dossier / "mobilenetv3_small.pt"
        torch.save(self.reseau.state_dict(), poids)
        return [poids]


class ModeleMobileNetStandardiseAugmente(ModeleMobileNet):
    """MobileNetV3-Small, vignettes standardisées, augmentation à l'entraînement, ``epoques_cnn_variante`` époques.

    Variante retenue le 18/12 sur cinq plis (AUC 0,851 contre 0,536 pour le réglage d'origine).
    """

    nom = "mobilenetv3_std_aug"

    def entrainer(self, images: np.ndarray, textes: list[str], y: np.ndarray) -> None:
        fixer_graines(self.graine)
        self.reseau = MobileNetBinaire()
        entrees = _tenseur_images(standardiser_images(images))
        epoques = self.p.get("epoques_cnn_variante", 40)
        _boucle(self.reseau, entrees, y, epoques, self.p["lot"], self.p["taux_apprentissage_cnn"], self.graine, augmenter_lot)

    def predire(self, images: np.ndarray, textes: list[str]) -> np.ndarray:
        assert self.reseau is not None
        return _inferer(self.reseau, _tenseur_images(standardiser_images(images)))


class ModeleTfidf:
    """Régression logistique sur TF-IDF de mots (unigrammes et bigrammes), paramètres par défaut."""

    nom = "tfidf_lr"
    modalite = "texte"

    def __init__(self, parametres: dict[str, Any], graine: int) -> None:
        self.pipeline = make_pipeline(
            TfidfVectorizer(preprocessor=normaliser_texte, ngram_range=(1, 2), min_df=2, sublinear_tf=True),
            LogisticRegression(max_iter=2000, random_state=graine),
        )

    def entrainer(self, images: np.ndarray, textes: list[str], y: np.ndarray) -> None:
        self.pipeline.fit(textes, y)

    def predire(self, images: np.ndarray, textes: list[str]) -> np.ndarray:
        return np.asarray(self.pipeline.predict_proba(textes)[:, 1])


class ModelePixels:
    """Régression logistique (paramètres par défaut) sur la couverture réduite à 48 x 34 pixels standardisés."""

    nom = "pixels_lr"
    modalite = "image"

    def __init__(self, parametres: dict[str, Any], graine: int) -> None:
        self.pipeline = make_pipeline(StandardScaler(), LogisticRegression(max_iter=3000, random_state=graine))

    @staticmethod
    def _reduire(images: np.ndarray) -> np.ndarray:
        n, h, w = images.shape
        return images.reshape(n, h // 4, 4, w // 4, 4).mean(axis=(2, 4)).reshape(n, -1)

    def entrainer(self, images: np.ndarray, textes: list[str], y: np.ndarray) -> None:
        self.pipeline.fit(self._reduire(images), y)

    def predire(self, images: np.ndarray, textes: list[str]) -> np.ndarray:
        return np.asarray(self.pipeline.predict_proba(self._reduire(images))[:, 1])


FABRIQUES: dict[str, type] = {
    "tfidf_lr": ModeleTfidf,
    "pixels_lr": ModelePixels,
    "gru": ModeleGRU,
    "mobilenetv3": ModeleMobileNet,
    "mobilenetv3_std_aug": ModeleMobileNetStandardiseAugmente,
}


def creer_modele(nom: str, parametres: dict[str, Any], graine: int) -> Modele:
    modele: Modele = FABRIQUES[nom](parametres, graine)
    return modele
