"""Fixation des graines pour rendre les exécutions reproductibles."""

from __future__ import annotations

import os
import random

import numpy as np


def fixer_graines(graine: int) -> None:
    """Fixe les graines de Python, NumPy et PyTorch (si installé)."""
    os.environ["PYTHONHASHSEED"] = str(graine)
    random.seed(graine)
    np.random.seed(graine)
    try:
        import torch
    except ImportError:
        return
    torch.manual_seed(graine)
    torch.use_deterministic_algorithms(True, warn_only=True)
