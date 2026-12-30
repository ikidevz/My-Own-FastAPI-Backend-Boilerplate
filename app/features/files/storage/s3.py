"""AWS S3 and compatible services (MinIO, R2, Spaces). Credentials: the standard AWS chain."""
import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.features.files.storage import StorageError


class Backend:
    def __init__(self, settings):
        self.bucket = settings.upload_bucket
        config = Config(connect_timeout=5, read_timeout=30, retries={"max_attempts": 3, "mode": "standard"})
        self.client = boto3.client("s3", endpoint_url=settings.s3_endpoint_url or None,
                                   region_name=settings.s3_region or None, config=config)

    def save(self, key: str, data: bytes) -> None:
        try:
            self.client.put_object(Bucket=self.bucket, Key=key, Body=data)
        except (BotoCoreError, ClientError) as e:
            raise StorageError(type(e).__name__) from e

    def read(self, key: str) -> bytes | None:
        try:
            return self.client.get_object(Bucket=self.bucket, Key=key)["Body"].read()
        except ClientError as e:
            if e.response["Error"]["Code"] == "NoSuchKey":
                return None
            raise StorageError("ClientError") from e
        except BotoCoreError as e:
            raise StorageError(type(e).__name__) from e
