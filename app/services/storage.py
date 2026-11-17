"""File storage abstraction for uploaded room photos."""
from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from pathlib import Path

from app.domain.exceptions import ValidationFailed

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}


class FileStorage(ABC):
    @abstractmethod
    def save(self, filename: str, content: bytes) -> str:
        """Persist the file and return its public URL."""

    @abstractmethod
    def delete(self, url: str) -> None: ...


class LocalFileStorage(FileStorage):
    def __init__(self, directory: Path, url_prefix: str, max_bytes: int) -> None:
        self.directory = directory
        self.url_prefix = url_prefix.rstrip("/")
        self.max_bytes = max_bytes

    def save(self, filename: str, content: bytes) -> str:
        ext = Path(filename or "").suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise ValidationFailed("Дозволені лише зображення: jpg, png, webp, gif")
        if not content:
            raise ValidationFailed("Файл порожній")
        if len(content) > self.max_bytes:
            raise ValidationFailed(f"Файл завеликий (максимум {self.max_bytes // (1024 * 1024)} МБ)")
        self.directory.mkdir(parents=True, exist_ok=True)
        name = f"{uuid.uuid4().hex}{ext}"
        (self.directory / name).write_bytes(content)
        return f"{self.url_prefix}/{name}"

    def delete(self, url: str) -> None:
        if not url.startswith(self.url_prefix + "/"):
            return  # external URL, nothing to delete
        path = self.directory / url.removeprefix(self.url_prefix + "/")
        if path.is_file():
            path.unlink()
