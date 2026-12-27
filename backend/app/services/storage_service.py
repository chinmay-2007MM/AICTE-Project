import hashlib
import os
from pathlib import Path
from typing import Generator, Optional, Set, Tuple
import uuid
from fastapi import HTTPException, status
from app.core.config import get_settings

settings = get_settings()

ALLOWED_MIME_TYPES: Set[str] = {
    "application/pdf",
    "image/jpeg",
    "image/png",
    "application/x-pdf",
}

ALLOWED_EXTENSIONS: Set[str] = {
    ".pdf",
    ".jpg",
    ".jpeg",
    ".png",
}

# Magic numbers for file format validation
MAGIC_BYTES = {
    b"%PDF-": "application/pdf",
    b"\xff\xd8\xff": "image/jpeg",
    b"\x89PNG\r\n\x1a\n": "image/png",
}


class StorageService:
    """
    Service managing private document persistence, path safety, and cryptographic integrity.
    """
    def __init__(self, base_dir: Optional[str] = None):
        self.base_dir = Path(base_dir or settings.STORAGE_DIR).resolve()
        self.documents_dir = self.base_dir / "documents"
        self.documents_dir.mkdir(parents=True, exist_ok=True)

    def validate_file_content(self, file_bytes: bytes, original_filename: str, content_type: str) -> str:
        """
        Enforces security checks:
        1. File size limit
        2. Extension allowlist
        3. Magic bytes / MIME signature verification
        """
        # 1. Size check
        if len(file_bytes) > settings.MAX_UPLOAD_SIZE_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_BYTES / (1024 * 1024)} MB.",
            )

        # 2. Extension check
        ext = Path(original_filename).suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported file extension '{ext}'. Allowed extensions: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
            )

        # 3. Content signature check (Magic bytes enforcement)
        detected_mime = None
        for magic, mime in MAGIC_BYTES.items():
            if file_bytes.startswith(magic):
                detected_mime = mime
                break

        if not detected_mime:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File content signature does not match an allowed format (PDF or JPEG/PNG image).",
            )

        # 4. Cross-validation between detected magic MIME and declared extension
        expected_extensions = {
            "application/pdf": {".pdf"},
            "image/jpeg": {".jpg", ".jpeg"},
            "image/png": {".png"},
        }
        if ext not in expected_extensions.get(detected_mime, set()):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"File extension '{ext}' does not match detected content signature ({detected_mime}).",
            )

        return detected_mime

    def save_file(self, file_bytes: bytes, original_filename: str, content_type: str) -> Tuple[str, str, int, str]:
        """
        Safely saves file to disk with path traversal protection and returns:
        (relative_storage_path, sha256_hash, file_size_bytes, validated_mime)
        """
        validated_mime = self.validate_file_content(file_bytes, original_filename, content_type)

        # Calculate SHA-256 hash
        sha256_hash = hashlib.sha256(file_bytes).hexdigest()
        file_size = len(file_bytes)

        # Path traversal protection: generate unique UUID-based filename
        ext = Path(original_filename).suffix.lower()
        safe_filename = f"{uuid.uuid4().hex}{ext}"

        # Subdivide by year/month to prevent directory bloat
        target_path = self.documents_dir / safe_filename
        # Verify target is strictly within base_dir
        if not str(target_path.resolve()).startswith(str(self.base_dir.resolve())):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid file path sequence.",
            )

        with open(target_path, "wb") as f:
            f.write(file_bytes)

        # Store relative storage key
        relative_path = str(target_path.relative_to(self.base_dir)).replace("\\", "/")
        return relative_path, sha256_hash, file_size, validated_mime

    def get_file_bytes(self, relative_storage_path: str) -> bytes:
        """Safely reads file bytes with path traversal prevention."""
        resolved_path = (self.base_dir / relative_storage_path).resolve()
        if not str(resolved_path).startswith(str(self.base_dir.resolve())):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Path traversal detected: Access denied.",
            )
        if not resolved_path.exists() or not resolved_path.is_file():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document file not found on storage server.",
            )
        with open(resolved_path, "rb") as f:
            return f.read()

    def get_file_stream(self, relative_storage_path: str, chunk_size: int = 65536) -> Generator[bytes, None, None]:
        """Streams file chunks safely for downloads."""
        resolved_path = (self.base_dir / relative_storage_path).resolve()
        if not str(resolved_path).startswith(str(self.base_dir.resolve())):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Path traversal detected: Access denied.",
            )
        if not resolved_path.exists() or not resolved_path.is_file():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document file not found on storage server.",
            )
        with open(resolved_path, "rb") as f:
            while chunk := f.read(chunk_size):
                yield chunk

    def delete_file(self, relative_storage_path: str) -> None:
        """Safely removes a file from disk if a database transaction fails."""
        try:
            resolved_path = (self.base_dir / relative_storage_path).resolve()
            if str(resolved_path).startswith(str(self.base_dir.resolve())) and resolved_path.is_file():
                resolved_path.unlink()
        except Exception:
            pass


# Singleton instance
storage_service = StorageService()
