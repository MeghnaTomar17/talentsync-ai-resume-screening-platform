"""
Private resume file storage.

Files are stored under settings.storage_dir (outside any served directory)
with generated keys; client filenames are never part of a path. The storage
key is validated before every filesystem operation (path traversal).
A different backend (e.g. object storage) can replace this class without
changing business logic: it only needs save/read/delete.
"""

import re
import uuid
from pathlib import Path

from backend.core.config import settings

_KEY_PATTERN = re.compile(r"^[0-9a-f]{32}\.pdf$")


class LocalFileStorage:
    def __init__(self, root=None):
        self.root = Path(root or settings.storage_path) / "resumes"

    def _path(self, key: str) -> Path:
        if not _KEY_PATTERN.fullmatch(key):
            raise ValueError("Invalid storage key")
        path = (self.root / key[:2] / key).resolve()
        if self.root.resolve() not in path.parents:
            raise ValueError("Invalid storage key")
        return path

    def save(self, content: bytes) -> str:
        key = f"{uuid.uuid4().hex}.pdf"
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return key

    def read(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def exists(self, key: str) -> bool:
        return self._path(key).exists()

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)


def get_storage() -> LocalFileStorage:
    return LocalFileStorage()
