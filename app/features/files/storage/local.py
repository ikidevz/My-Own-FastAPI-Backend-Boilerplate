import os
from pathlib import Path

from app.features.files.storage import StorageError


class Backend:
    def __init__(self, settings):
        self.root = Path(settings.upload_dir)

    def save(self, key: str, data: bytes) -> None:
        path = self.root / key
        try:
            path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
                f.write(data)
        except OSError as e:
            raise StorageError(type(e).__name__) from e

    def read(self, key: str) -> bytes | None:
        try:
            return (self.root / key).read_bytes()
        except FileNotFoundError:
            return None
        except OSError as e:
            raise StorageError(type(e).__name__) from e
