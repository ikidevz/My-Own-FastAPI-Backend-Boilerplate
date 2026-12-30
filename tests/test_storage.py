import boto3
import pytest
from moto import mock_aws

from app.core.config import Settings
from app.features.files import storage


def check(backend):
    backend.save("t/a", b"data")
    assert backend.read("t/a") == b"data"
    assert backend.read("t/missing") is None

def settings(**values):
    return Settings(jwt_secret="t" * 32, webhook_key="h" * 32, _env_file=None, **values)

def test_local(tmp_path):
    backend = storage.connect(settings(upload_dir=str(tmp_path)))
    check(backend)
    with pytest.raises(storage.StorageError):
        backend.save("t/a", b"again")

def test_s3(monkeypatch):
    for name in ["AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"]:
        monkeypatch.setenv(name, "test")
    with mock_aws():
        boto3.client("s3", region_name="us-east-1").create_bucket(Bucket="uploads")
        check(storage.connect(settings(upload_backend="s3", upload_bucket="uploads", s3_region="us-east-1")))
        gone = storage.connect(settings(upload_backend="s3", upload_bucket="no-such", s3_region="us-east-1"))
        with pytest.raises(storage.StorageError):
            gone.save("k", b"x")

def test_cloud_needs_a_bucket():
    with pytest.raises(ValueError, match="UPLOAD_BUCKET"):
        storage.connect(settings(upload_backend="gcs"))
