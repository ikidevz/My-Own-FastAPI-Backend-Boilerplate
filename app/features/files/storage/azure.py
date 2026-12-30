"""Azure Blob Storage: a connection string, or an account URL with managed identity."""
from azure.core.exceptions import AzureError, ResourceNotFoundError
from azure.identity import DefaultAzureCredential
from azure.storage.blob import BlobServiceClient

from app.features.files.storage import StorageError


class Backend:
    def __init__(self, settings):
        timeouts = {"connection_timeout": 5, "read_timeout": 30}
        if secret := settings.azure_connection_string.get_secret_value():
            service = BlobServiceClient.from_connection_string(secret, **timeouts)
        else:
            service = BlobServiceClient(settings.azure_account_url, DefaultAzureCredential(), **timeouts)
        self.container = service.get_container_client(settings.upload_bucket)

    def save(self, key: str, data: bytes) -> None:
        try:
            self.container.upload_blob(key, data)  # refuses to overwrite
        except AzureError as e:
            raise StorageError(type(e).__name__) from e

    def read(self, key: str) -> bytes | None:
        try:
            return self.container.download_blob(key).readall()
        except ResourceNotFoundError:
            return None
        except AzureError as e:
            raise StorageError(type(e).__name__) from e
