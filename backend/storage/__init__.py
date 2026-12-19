"""Stockage privé des documents (PDF et images de pages de garde)."""

from functools import lru_cache
from pathlib import Path

from backend.storage.base import (
    IntegrityReport,
    InvalidStorageKey,
    ObjectNotFound,
    ObjectTooLarge,
    PrivateStorage,
    StorageError,
    StoredObject,
)
from backend.storage.local import LocalPrivateStorage


@lru_cache
def local_storage_for(root: Path) -> LocalPrivateStorage:
    """Une instance par racine, pour partager le cache des vérifications d'intégrité."""
    return LocalPrivateStorage(root)


__all__ = [
    "IntegrityReport",
    "InvalidStorageKey",
    "LocalPrivateStorage",
    "ObjectNotFound",
    "ObjectTooLarge",
    "PrivateStorage",
    "StorageError",
    "StoredObject",
    "local_storage_for",
]
