"""Every backend does two things: save(key, data) and read(key) -> bytes or None."""
import importlib
from typing import Protocol

from app.core.config import Settings


class StorageError(Exception):
    pass

class Storage(Protocol):
    def save(self, key: str, data: bytes) -> None: ...
    def read(self, key: str) -> bytes | None: ...

def connect(settings: Settings) -> Storage:
    name = settings.upload_backend
    if name != "local" and not settings.upload_bucket:
        raise ValueError("UPLOAD_BUCKET is required for cloud storage")
    # Imported on demand, so a cloud library is only needed when it is chosen.
    return importlib.import_module(f"{__name__}.{name}").Backend(settings)
