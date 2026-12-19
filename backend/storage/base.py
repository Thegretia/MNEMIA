"""Contrat du stockage privé des fichiers (PDF et images).

La base PostgreSQL ne garde que la référence (storage_key), la taille et l'empreinte
SHA-256. Le stockage ne connaît ni les utilisateurs ni les droits : toute lecture
passe d'abord par le contrôle d'accès du service documents.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass
from typing import BinaryIO


CHUNK_SIZE = 1024 * 1024


class StorageError(Exception):
    """Erreur générique du stockage."""


class ObjectNotFound(StorageError):
    """La clé ne désigne aucun fichier existant."""


class InvalidStorageKey(StorageError):
    """La clé n'a pas le format opaque attendu (tentative de traversée, etc.)."""


class ObjectTooLarge(StorageError):
    """Le flux dépasse la taille maximale autorisée."""


@dataclass(frozen=True)
class StoredObject:
    key: str
    size_bytes: int
    sha256: str


@dataclass(frozen=True)
class IntegrityReport:
    key: str
    exists: bool
    size_ok: bool
    sha256_ok: bool | None  # None : empreinte non recalculée (contrôle rapide)

    @property
    def ok(self) -> bool:
        return self.exists and self.size_ok and self.sha256_ok is not False


class PrivateStorage(ABC):
    """Interface commune ; une implémentation objet (S3/MinIO) pourra la réaliser."""

    @abstractmethod
    def save(self, stream: BinaryIO, *, max_bytes: int) -> StoredObject:
        """Écrire le flux sous une nouvelle clé opaque et calculer son SHA-256."""

    @abstractmethod
    def open(self, key: str) -> BinaryIO:
        """Ouvrir le fichier en lecture binaire."""

    @abstractmethod
    def size(self, key: str) -> int:
        """Taille réelle du fichier en octets."""

    @abstractmethod
    def exists(self, key: str) -> bool: ...

    @abstractmethod
    def delete(self, key: str) -> None:
        """Supprimer physiquement ; réservé à l'annulation d'un dépôt non enregistré."""

    @abstractmethod
    def iter_keys(self) -> Iterator[str]:
        """Lister toutes les clés présentes (contrôle des références orphelines)."""

    @abstractmethod
    def verify(
        self, key: str, *, expected_size: int, expected_sha256: str, full: bool = True
    ) -> IntegrityReport:
        """Comparer le fichier aux métadonnées enregistrées en base."""

    def iter_range(self, key: str, start: int, end: int) -> Iterator[bytes]:
        """Lire les octets [start, end] inclus, par blocs, puis fermer le fichier."""
        remaining = end - start + 1
        with self.open(key) as handle:
            handle.seek(start)
            while remaining > 0:
                chunk = handle.read(min(CHUNK_SIZE, remaining))
                if not chunk:
                    break
                remaining -= len(chunk)
                yield chunk
