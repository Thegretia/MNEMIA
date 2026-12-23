"""Private document storage with a local filesystem or private S3-compatible bucket."""

from __future__ import annotations

from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path, PurePosixPath
from uuid import uuid4

from backend.core.config import Settings, get_settings
from backend.storage.filesystem import _safe_path
from backend.storage.filesystem import delete_private_file as delete_local_file
from backend.storage.filesystem import read_private_file as read_local_file
from backend.storage.filesystem import restore_private_file as restore_local_file
from backend.storage.filesystem import save_private_file as save_local_file
from backend.storage.filesystem import stage_private_file as stage_local_file


class StorageError(OSError):
    """Échec du stockage distant (S3).

    Hérite d'OSError pour que les nettoyages qui capturent déjà ``OSError`` couvrent aussi S3 :
    boto3 lève des ``ClientError``/``BotoCoreError`` qui n'en héritent pas.
    """


def _safe_key(storage_key: str) -> str:
    if not storage_key or "\\" in storage_key or "\x00" in storage_key:
        raise ValueError("Clé de stockage invalide.")
    key = PurePosixPath(storage_key)
    if not key.parts or key.is_absolute() or any(part in {"", ".", ".."} for part in key.parts):
        raise ValueError("Clé de stockage invalide.")
    return key.as_posix()


@lru_cache(maxsize=8)
def _s3_client(endpoint: str, region: str, access_key: str, secret_key: str):
    from boto3 import client
    from botocore.config import Config

    return client(
        "s3",
        endpoint_url=endpoint,
        region_name=region,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        config=Config(
            s3={"addressing_style": "path"},
            retries={"mode": "standard", "max_attempts": 4},
            connect_timeout=5,
            read_timeout=30,
        ),
    )


def _client(settings: Settings):
    if settings.storage_backend != "s3":
        raise RuntimeError("Le stockage S3 n’est pas configuré.")
    if not all(
        [
            settings.s3_bucket,
            settings.s3_endpoint_url,
            settings.s3_region,
            settings.s3_access_key_id,
            settings.s3_secret_access_key,
        ]
    ):
        raise RuntimeError("La configuration S3 est incomplète.")
    return _s3_client(
        settings.s3_endpoint_url,
        settings.s3_region,
        settings.s3_access_key_id.get_secret_value(),
        settings.s3_secret_access_key.get_secret_value(),
    )


def _raise_if_missing_object(error: Exception) -> None:
    from botocore.exceptions import ClientError

    if isinstance(error, ClientError) and error.response.get("ResponseMetadata", {}).get(
        "HTTPStatusCode"
    ) == 404:
        raise FileNotFoundError("Fichier privé introuvable.") from error


def private_file_path(root: Path, storage_key: str, settings: Settings | None = None) -> Path:
    settings = settings or get_settings()
    if settings.storage_backend == "s3":
        raise RuntimeError("Un objet S3 n’a pas de chemin local; utilisez read_private_file().")
    return _safe_path(root, storage_key)


def save_private_file(
    root: Path, storage_key: str, content: bytes, settings: Settings | None = None
) -> Path | None:
    settings = settings or get_settings()
    key = _safe_key(storage_key)
    if settings.storage_backend == "filesystem":
        return save_local_file(root, key, content)
    _client(settings).put_object(
        Bucket=settings.s3_bucket,
        Key=key,
        Body=content,
        ContentType="application/pdf" if key.casefold().endswith(".pdf") else "application/octet-stream",
        CacheControl="private, no-store",
    )
    return None


def save_private_file_from_path(
    root: Path, storage_key: str, source: Path, settings: Settings | None = None
) -> None:
    settings = settings or get_settings()
    key = _safe_key(storage_key)
    if settings.storage_backend == "filesystem":
        destination = _safe_path(root, key)
        destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        temporary = destination.with_name(f".{destination.name}.{uuid4().hex}.tmp")
        try:
            temporary.write_bytes(source.read_bytes())
            temporary.chmod(0o600)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
        return
    with source.open("rb") as body:
        _client(settings).put_object(
            Bucket=settings.s3_bucket,
            Key=key,
            Body=body,
            ContentLength=source.stat().st_size,
            ContentType="application/pdf",
            CacheControl="private, no-store",
        )


def delete_private_file(root: Path, storage_key: str, settings: Settings | None = None) -> None:
    settings = settings or get_settings()
    key = _safe_key(storage_key)
    if settings.storage_backend == "filesystem":
        delete_local_file(root, key)
    else:
        try:
            _client(settings).delete_object(Bucket=settings.s3_bucket, Key=key)
        except OSError:
            raise
        except Exception as error:
            raise StorageError("Suppression du fichier privé impossible sur S3.") from error


def read_private_file(root: Path, storage_key: str, settings: Settings | None = None) -> bytes:
    settings = settings or get_settings()
    key = _safe_key(storage_key)
    if settings.storage_backend == "filesystem":
        return read_local_file(root, key)
    try:
        response = _client(settings).get_object(Bucket=settings.s3_bucket, Key=key)
    except Exception as error:
        _raise_if_missing_object(error)
        raise
    body = response["Body"]
    try:
        return body.read()
    finally:
        body.close()


def private_file_size(root: Path, storage_key: str, settings: Settings | None = None) -> int:
    settings = settings or get_settings()
    key = _safe_key(storage_key)
    if settings.storage_backend == "filesystem":
        return _safe_path(root, key).stat().st_size
    try:
        response = _client(settings).head_object(Bucket=settings.s3_bucket, Key=key)
    except Exception as error:
        _raise_if_missing_object(error)
        raise
    return int(response["ContentLength"])


def read_private_file_range(
    root: Path,
    storage_key: str,
    start: int,
    end: int,
    settings: Settings | None = None,
) -> bytes:
    settings = settings or get_settings()
    if start < 0 or end < start:
        raise ValueError("Intervalle d’octets invalide.")
    key = _safe_key(storage_key)
    if settings.storage_backend == "filesystem":
        path = _safe_path(root, key)
        with path.open("rb") as body:
            body.seek(start)
            return body.read(end - start + 1)
    try:
        response = _client(settings).get_object(
            Bucket=settings.s3_bucket, Key=key, Range=f"bytes={start}-{end}"
        )
    except Exception as error:
        _raise_if_missing_object(error)
        raise
    body = response["Body"]
    try:
        return body.read()
    finally:
        body.close()


STREAM_CHUNK_BYTES = 1024 * 1024


def iter_private_file_range(
    root: Path,
    storage_key: str,
    start: int,
    end: int,
    settings: Settings | None = None,
    *,
    chunk_size: int = STREAM_CHUNK_BYTES,
) -> Iterator[bytes]:
    """Lit l'intervalle [start, end] par blocs : jamais plus d'un bloc en mémoire (PDF jusqu'à 50 Mio)."""
    settings = settings or get_settings()
    if start < 0 or end < start:
        raise ValueError("Intervalle d’octets invalide.")
    key = _safe_key(storage_key)
    if settings.storage_backend == "filesystem":
        path = _safe_path(root, key)
        remaining = end - start + 1
        with path.open("rb") as body:
            body.seek(start)
            while remaining > 0:
                block = body.read(min(chunk_size, remaining))
                if not block:
                    break
                remaining -= len(block)
                yield block
        return
    try:
        response = _client(settings).get_object(
            Bucket=settings.s3_bucket, Key=key, Range=f"bytes={start}-{end}"
        )
    except Exception as error:
        _raise_if_missing_object(error)
        raise
    body = response["Body"]
    try:
        yield from body.iter_chunks(chunk_size)
    finally:
        body.close()


def _vers_storage_error(fonction, message: str):
    """Les erreurs botocore ne sont pas des OSError : on les convertit pour les nettoyages appelants."""
    try:
        return fonction()
    except OSError:
        raise
    except Exception as error:
        raise StorageError(message) from error


def stage_private_file(
    root: Path, storage_key: str, settings: Settings | None = None
) -> str | None:
    return _vers_storage_error(
        lambda: _stage_private_file(root, storage_key, settings),
        "Mise de côté du fichier privé impossible sur S3.",
    )


def restore_private_file(
    root: Path, staged_key: str, storage_key: str, settings: Settings | None = None
) -> None:
    _vers_storage_error(
        lambda: _restore_private_file(root, staged_key, storage_key, settings),
        "Restauration du fichier privé impossible sur S3.",
    )


def _stage_private_file(
    root: Path, storage_key: str, settings: Settings | None = None
) -> str | None:
    settings = settings or get_settings()
    key = _safe_key(storage_key)
    if settings.storage_backend == "filesystem":
        return stage_local_file(root, key)
    client = _client(settings)
    try:
        client.head_object(Bucket=settings.s3_bucket, Key=key)
    except Exception as error:
        # A missing source is expected when a stale document row remains; other
        # object-store failures should surface so the database transaction rolls back.
        from botocore.exceptions import ClientError

        if isinstance(error, ClientError) and error.response.get("ResponseMetadata", {}).get("HTTPStatusCode") == 404:
            return None
        raise
    staged_key = f".trash/{uuid4().hex}"
    client.copy_object(
        Bucket=settings.s3_bucket,
        Key=staged_key,
        CopySource={"Bucket": settings.s3_bucket, "Key": key},
    )
    try:
        client.delete_object(Bucket=settings.s3_bucket, Key=key)
    except Exception:
        client.delete_object(Bucket=settings.s3_bucket, Key=staged_key)
        raise
    return staged_key


def _restore_private_file(
    root: Path, staged_key: str, storage_key: str, settings: Settings | None = None
) -> None:
    settings = settings or get_settings()
    staged = _safe_key(staged_key)
    destination = _safe_key(storage_key)
    if settings.storage_backend == "filesystem":
        restore_local_file(root, staged, destination)
        return
    client = _client(settings)
    try:
        client.head_object(Bucket=settings.s3_bucket, Key=staged)
    except Exception as error:
        from botocore.exceptions import ClientError

        if isinstance(error, ClientError) and error.response.get("ResponseMetadata", {}).get("HTTPStatusCode") == 404:
            return
        raise
    try:
        client.head_object(Bucket=settings.s3_bucket, Key=destination)
    except Exception as error:
        from botocore.exceptions import ClientError

        if not isinstance(error, ClientError) or error.response.get("ResponseMetadata", {}).get("HTTPStatusCode") != 404:
            raise
    else:
        raise FileExistsError("Le fichier privé à restaurer existe déjà.")
    client.copy_object(
        Bucket=settings.s3_bucket,
        Key=destination,
        CopySource={"Bucket": settings.s3_bucket, "Key": staged},
    )
    client.delete_object(Bucket=settings.s3_bucket, Key=staged)
