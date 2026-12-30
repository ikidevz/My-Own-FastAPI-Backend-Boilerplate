"""Google Cloud Storage. Credentials: Application Default Credentials."""
from google.api_core.exceptions import GoogleAPIError, NotFound
from google.auth.exceptions import GoogleAuthError
from google.cloud import storage
from requests import RequestException

from app.features.files.storage import StorageError

ERRORS = (GoogleAPIError, GoogleAuthError, RequestException)

class Backend:
    def __init__(self, settings):
        self.bucket = storage.Client().bucket(settings.upload_bucket)

    def save(self, key: str, data: bytes) -> None:
        try:
            self.bucket.blob(key).upload_from_string(data, if_generation_match=0, timeout=30)
        except ERRORS as e:
            raise StorageError(type(e).__name__) from e

    def read(self, key: str) -> bytes | None:
        try:
            return self.bucket.blob(key).download_as_bytes(timeout=30)
        except NotFound:
            return None
        except ERRORS as e:
            raise StorageError(type(e).__name__) from e
