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
    return _safe_path(root, storage_key).read_bytes()
