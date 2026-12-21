"""Local private storage using generated keys rather than user supplied paths."""

from pathlib import Path, PurePosixPath
from uuid import uuid4


def _safe_path(root: Path, storage_key: str) -> Path:
    relative = PurePosixPath(storage_key)
    if relative.is_absolute() or any(part in {"", ".", ".."} for part in relative.parts):
        raise ValueError("Clé de stockage invalide.")
    resolved_root = root.resolve()
    path = resolved_root.joinpath(*relative.parts).resolve()
    if not path.is_relative_to(resolved_root):
        raise ValueError("La clé sort du stockage privé.")
    return path


def private_file_path(root: Path, storage_key: str) -> Path:
    """Resolve a private key to a path while enforcing the storage-root boundary."""
    return _safe_path(root, storage_key)


def save_private_file(root: Path, storage_key: str, content: bytes) -> Path:
    path = _safe_path(root, storage_key)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temporary = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    try:
        with temporary.open("xb") as file:
            file.write(content)
        temporary.chmod(0o600)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
    return path


def delete_private_file(root: Path, storage_key: str) -> None:
    _safe_path(root, storage_key).unlink(missing_ok=True)


def read_private_file(root: Path, storage_key: str) -> bytes:
    return private_file_path(root, storage_key).read_bytes()


def stage_private_file(root: Path, storage_key: str) -> str | None:
    """Atomically move an old file aside until the database transaction commits."""
    source = _safe_path(root, storage_key)
    if not source.exists():
        return None
    staged_key = f".trash/{uuid4().hex}"
    destination = _safe_path(root, staged_key)
    destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    source.replace(destination)
    return staged_key


def restore_private_file(root: Path, staged_key: str, storage_key: str) -> None:
    """Restore a staged file if its database transaction rolls back."""
    source = _safe_path(root, staged_key)
    if not source.exists():
        return
    destination = _safe_path(root, storage_key)
    destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if destination.exists():
        raise FileExistsError("Le fichier privé à restaurer existe déjà.")
    source.replace(destination)
