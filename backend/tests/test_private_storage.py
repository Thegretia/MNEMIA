from io import BytesIO
from pathlib import Path

import pytest
from botocore.exceptions import ClientError

from backend.core.config import Settings
from backend.storage import private


class FakeS3:
    def __init__(self):
        self.objects: dict[tuple[str, str], bytes] = {}

    def put_object(self, *, Bucket, Key, Body, **_kwargs):
        self.objects[(Bucket, Key)] = Body.read() if hasattr(Body, "read") else Body

    def get_object(self, *, Bucket, Key, Range=None):
        content = self.objects[(Bucket, Key)]
        if Range:
            start, end = (int(value) for value in Range.removeprefix("bytes=").split("-"))
            content = content[start : end + 1]
        return {"Body": BytesIO(content)}

    def head_object(self, *, Bucket, Key):
        try:
            content = self.objects[(Bucket, Key)]
        except KeyError as error:
            raise ClientError(
                {"Error": {"Code": "404"}, "ResponseMetadata": {"HTTPStatusCode": 404}},
                "HeadObject",
            ) from error
        return {"ContentLength": len(content)}

    def delete_object(self, *, Bucket, Key):
        self.objects.pop((Bucket, Key), None)

    def copy_object(self, *, Bucket, Key, CopySource):
        self.objects[(Bucket, Key)] = self.objects[(CopySource["Bucket"], CopySource["Key"])]


def s3_settings() -> Settings:
    return Settings(
        storage_backend="s3",
        s3_bucket="mnemia-private-test",
        s3_endpoint_url="https://storage.example.invalid",
        s3_region="eu-central-1",
        s3_access_key_id="test-access",
        s3_secret_access_key="test-secret",
    )


def test_s3_private_storage_supports_range_and_rollback(monkeypatch, tmp_path: Path):
    client = FakeS3()
    monkeypatch.setattr(private, "_client", lambda _settings: client)
    settings = s3_settings()

    private.save_private_file(tmp_path, "memories/m-1/source.pdf", b"abcdefgh", settings)
    assert private.private_file_size(tmp_path, "memories/m-1/source.pdf", settings) == 8
    assert private.read_private_file_range(
        tmp_path, "memories/m-1/source.pdf", 2, 5, settings
    ) == b"cdef"

    staged = private.stage_private_file(tmp_path, "memories/m-1/source.pdf", settings)
    assert staged is not None
    assert ("mnemia-private-test", "memories/m-1/source.pdf") not in client.objects
    private.restore_private_file(
        tmp_path, staged, "memories/m-1/source.pdf", settings
    )
    assert private.read_private_file(tmp_path, "memories/m-1/source.pdf", settings) == b"abcdefgh"


def test_s3_delete_errors_are_oserrors_so_cleanups_catch_them(monkeypatch, tmp_path: Path):
    class FailingS3(FakeS3):
        def delete_object(self, *, Bucket, Key):
            raise ClientError(
                {"Error": {"Code": "503"}, "ResponseMetadata": {"HTTPStatusCode": 503}},
                "DeleteObject",
            )

    monkeypatch.setattr(private, "_client", lambda _settings: FailingS3())
    try:
        private.delete_private_file(tmp_path, "memories/m-1/source.pdf", s3_settings())
    except OSError as error:
        assert isinstance(error, private.StorageError)
        assert isinstance(error.__cause__, ClientError)
    else:
        raise AssertionError("delete_private_file aurait dû lever StorageError")


@pytest.mark.parametrize("key", ["", ".", "..", "a/../b", "/abs", "a\\b", "a\x00b"])
def test_unsafe_storage_keys_are_rejected(key):
    """LOW-6 : clé vide, point, parent, antislash et octet nul sont refusés."""
    with pytest.raises(ValueError):
        private._safe_key(key)
    assert private._safe_key("2026/memoire.pdf") == "2026/memoire.pdf"


def test_s3_stage_and_restore_errors_are_storage_errors(monkeypatch, tmp_path: Path):
    class Down(FakeS3):
        def head_object(self, *, Bucket, Key):
            raise ClientError({"Error": {"Code": "503"}, "ResponseMetadata": {"HTTPStatusCode": 503}}, "HeadObject")

    monkeypatch.setattr(private, "_client", lambda _settings: Down())
    for appel in (
        lambda: private.stage_private_file(tmp_path, "memories/m-1/source.pdf", s3_settings()),
        lambda: private.restore_private_file(tmp_path, ".trash/x", "memories/m-1/source.pdf", s3_settings()),
    ):
        try:
            appel()
        except private.StorageError as error:
            assert isinstance(error.__cause__, ClientError)
        else:
            raise AssertionError("StorageError attendue")
