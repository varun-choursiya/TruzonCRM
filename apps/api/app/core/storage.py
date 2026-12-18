from abc import ABC, abstractmethod
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, status

from app.core.config import get_settings

ALLOWED_IMAGE_TYPES = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}

ALLOWED_EXCEL_EXTENSIONS = {".xlsx"}
MAX_SELFIE_BYTES = 5 * 1024 * 1024  # 5 MB


class StorageBackend(ABC):
    """Abstract object storage interface so local disk can swap to S3/GCS later."""

    @abstractmethod
    def save_bytes(self, category: str, filename: str, data: bytes) -> str:
        """Persist bytes and return an opaque storage key."""

    @abstractmethod
    def read_bytes(self, storage_key: str) -> bytes:
        """Retrieve file bytes for a storage key."""

    @abstractmethod
    def delete(self, storage_key: str) -> None:
        """Delete a stored object if present."""


class LocalStorageBackend(StorageBackend):
    """Local filesystem storage rooted under settings.storage_root."""

    def __init__(self, root: Path | None = None):
        self.root = (root or get_settings().storage_root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _resolve_safe(self, relative_key: str) -> Path:
        clean_key = relative_key.replace("\\", "/").lstrip("/")
        target = (self.root / clean_key).resolve()
        if target != self.root and self.root not in target.parents:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid storage path",
            )
        return target

    def save_bytes(self, category: str, filename: str, data: bytes) -> str:
        safe_category = "".join(c for c in category if c.isalnum() or c in ("-", "_"))
        ext = Path(filename).suffix.lower()
        key = f"{safe_category}/{uuid4().hex}{ext}"
        target = self._resolve_safe(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return key

    def read_bytes(self, storage_key: str) -> bytes:
        target = self._resolve_safe(storage_key)
        if not target.is_file():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Stored file not found",
            )
        return target.read_bytes()

    def delete(self, storage_key: str) -> None:
        target = self._resolve_safe(storage_key)
        if target.is_file():
            target.unlink()


def get_storage_backend() -> StorageBackend:
    settings = get_settings()
    if settings.STORAGE_BACKEND == "local":
        return LocalStorageBackend(settings.storage_root)
    return LocalStorageBackend(settings.storage_root)


def validate_selfie_upload(content_type: str | None, data: bytes) -> str:
    """Validate selfie MIME type, magic bytes, and size limit."""
    if not data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selfie image cannot be empty.",
        )
    if len(data) > MAX_SELFIE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Selfie image exceeds 5 MB limit.",
        )
    ct = (content_type or "").lower().split(";")[0].strip()
    if ct not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported selfie format. Upload JPEG, PNG, or WEBP.",
        )

    is_jpeg = data[:3] == b"\xff\xd8\xff"
    is_png = data[:8] == b"\x89PNG\r\n\x1a\n"
    is_webp = data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    if not (is_jpeg or is_png or is_webp):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file content does not match a valid image signature.",
        )
    return ALLOWED_IMAGE_TYPES[ct]


def validate_excel_upload(filename: str | None, data: bytes) -> None:
    """Validate .xlsx extension, ZIP signature, and file size limit."""
    settings = get_settings()
    if not filename or Path(filename).suffix.lower() not in ALLOWED_EXCEL_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only .xlsx Excel workbooks are supported.",
        )
    if not data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded Excel file is empty.",
        )
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Excel file exceeds {settings.MAX_UPLOAD_SIZE_MB} MB limit.",
        )
    # .xlsx files are OOXML ZIP archives starting with PK\x03\x04
    if data[:4] != b"PK\x03\x04":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid .xlsx file signature.",
        )
