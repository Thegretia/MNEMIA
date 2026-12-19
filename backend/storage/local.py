"""Stockage privé sur disque serveur, hors de toute racine web.

- Clés opaques ``private/AAAA/MM/<32 hex>`` : aucun nom fourni par l'utilisateur
  n'entre dans le chemin, ce qui empêche la traversée de répertoires.
- Écriture atomique : fichier temporaire puis renommage ; un dépôt interrompu ne
  laisse jamais un fichier partiel sous une clé valide.
- La taille maximale est contrôlée pendant l'écriture, sans se fier à l'en-tête HTTP.
- Les fichiers sont créés en lecture/écriture pour le seul compte du service.
"""

from __future__ import annotations

import hashlib
import os
import re
import tempfile
import threading
from collections import OrderedDict
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import BinaryIO
from uuid import uuid4

from backend.storage.base import (
    CHUNK_SIZE,
    IntegrityReport,
    InvalidStorageKey,
    ObjectNotFound,
    ObjectTooLarge,
    PrivateStorage,
    StoredObject,
)


KEY_PATTERN = re.compile(r"^private/\d{4}/\d{2}/[0-9a-f]{32}$")
TEMP_DIRNAME = ".incoming"


def _fsync_directory(directory: Path) -> None:
    """Rendre durable le renommage (entrée de dossier) après une coupure de courant.

    Sous Linux, ``os.replace`` n'est garanti sur disque qu'après un fsync du dossier ;
    on synchronise aussi le dossier parent (AAAA/) qui a pu être créé pour ce fichier.
    Windows ne permet pas d'ouvrir un dossier ainsi : l'étape y est sans objet.
    """
    if os.name == "nt":
        return
    for path in (directory, directory.parent):
        fd = os.open(path, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


class LocalPrivateStorage(PrivateStorage):
    def __init__(self, root: Path, *, verified_cache_size: int = 512) -> None:
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        self._temp_dir = self.root / TEMP_DIRNAME
        self._temp_dir.mkdir(exist_ok=True, mode=0o700)
        # Cache des fichiers déjà vérifiés : clé + taille + date de modification.
        # Un fichier modifié sur disque change de signature et sera revérifié.
        self._verified: OrderedDict[tuple[str, int, int, str], None] = OrderedDict()
        self._verified_cache_size = verified_cache_size
        self._lock = threading.Lock()

    # -- résolution sûre des clés -------------------------------------------------
    def _path(self, key: str) -> Path:
        if not isinstance(key, str) or not KEY_PATTERN.fullmatch(key):
            raise InvalidStorageKey("Clé de stockage invalide.")
        path = (self.root / key).resolve()
        if not path.is_relative_to(self.root):
            raise InvalidStorageKey("Clé de stockage hors de la zone privée.")
        return path

    @staticmethod
    def new_key() -> str:
        now = datetime.now(UTC)
        return f"private/{now:%Y}/{now:%m}/{uuid4().hex}"

    # -- écriture -----------------------------------------------------------------
    def save(self, stream: BinaryIO, *, max_bytes: int) -> StoredObject:
        key = self.new_key()
        final_path = self._path(key)
        final_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)

        digest = hashlib.sha256()
        size = 0
        fd, temp_name = tempfile.mkstemp(dir=self._temp_dir, prefix="upload-", suffix=".part")
        temp_path = Path(temp_name)
        try:
            with os.fdopen(fd, "wb") as out:
                while True:
                    chunk = stream.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    size += len(chunk)
                    if size > max_bytes:
                        raise ObjectTooLarge("Le fichier dépasse la taille maximale autorisée.")
                    digest.update(chunk)
                    out.write(chunk)
                out.flush()
                os.fsync(out.fileno())
            os.chmod(temp_path, 0o600)
            os.replace(temp_path, final_path)
        except BaseException:
            temp_path.unlink(missing_ok=True)
            raise
        _fsync_directory(final_path.parent)
        return StoredObject(key=key, size_bytes=size, sha256=digest.hexdigest())

    # -- lecture ------------------------------------------------------------------
    def open(self, key: str) -> BinaryIO:
        path = self._path(key)
        try:
            return path.open("rb")
        except FileNotFoundError as exc:
            raise ObjectNotFound(key) from exc

    def size(self, key: str) -> int:
        try:
            return self._path(key).stat().st_size
        except FileNotFoundError as exc:
            raise ObjectNotFound(key) from exc

    def exists(self, key: str) -> bool:
        try:
            return self._path(key).is_file()
        except InvalidStorageKey:
            return False

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)

    def iter_keys(self) -> Iterator[str]:
        private_root = self.root / "private"
        if not private_root.exists():
            return
        for path in private_root.rglob("*"):
            if path.is_file():
                key = path.relative_to(self.root).as_posix()
                if KEY_PATTERN.fullmatch(key):
                    yield key

    # -- intégrité ----------------------------------------------------------------
    def _sha256_of(self, path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            while chunk := handle.read(CHUNK_SIZE):
                digest.update(chunk)
        return digest.hexdigest()

    def verify(
        self, key: str, *, expected_size: int, expected_sha256: str, full: bool = True
    ) -> IntegrityReport:
        path = self._path(key)
        try:
            stat = path.stat()
        except FileNotFoundError:
            return IntegrityReport(key=key, exists=False, size_ok=False, sha256_ok=False)

        size_ok = stat.st_size == expected_size
        if not size_ok:
            return IntegrityReport(key=key, exists=True, size_ok=False, sha256_ok=False)
        if not full:
            return IntegrityReport(key=key, exists=True, size_ok=True, sha256_ok=None)

        # Le hachage complet de 50 Mo à chaque requête partielle de PDF.js serait trop
        # coûteux : on mémorise les fichiers déjà vérifiés. La signature inclut ctime et
        # l'inode : sous Linux, toute réécriture du contenu (même avec un mtime remis à
        # l'ancienne valeur) change ctime, et un remplacement change l'inode ; l'entrée
        # du cache ne correspond plus et le SHA-256 est recalculé.
        signature = (
            key, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns, stat.st_ino, expected_sha256
        )
        with self._lock:
            if signature in self._verified:
                self._verified.move_to_end(signature)
                return IntegrityReport(key=key, exists=True, size_ok=True, sha256_ok=True)

        sha_ok = self._sha256_of(path) == expected_sha256
        if sha_ok:
            with self._lock:
                self._verified[signature] = None
                while len(self._verified) > self._verified_cache_size:
                    self._verified.popitem(last=False)
        return IntegrityReport(key=key, exists=True, size_ok=True, sha256_ok=sha_ok)
