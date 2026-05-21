from app.config import settings
from app.core.exceptions import FileTooLargeError, UnsupportedFileTypeError

# Extension-based MIME fallback (used when python-magic is unavailable or on Windows)
EXTENSION_MIME_MAP: dict[str, str] = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".tiff": "image/tiff",
    ".tif": "image/tiff",
    ".html": "text/html",
    ".htm": "text/html",
    ".eml": "message/rfc822",
}

# Magic byte signatures for formats where we want reliable detection
MAGIC_SIGNATURES: dict[bytes, str] = {
    b"%PDF": "application/pdf",
    b"\x50\x4b\x03\x04": "application/zip",  # DOCX/XLSX are ZIP-based
}


class IngestionValidator:
    """Validates file size and MIME type before entering the pipeline."""

    def validate(self, file_bytes: bytes, filename: str) -> str:
        """Validate size + type. Returns detected MIME type."""
        self._check_size(file_bytes)
        return self._detect_mime(file_bytes, filename)

    def _check_size(self, file_bytes: bytes) -> None:
        size_bytes = len(file_bytes)
        if size_bytes > settings.max_file_size_bytes:
            size_mb = size_bytes / (1024 * 1024)
            raise FileTooLargeError(size_mb, settings.MAX_FILE_SIZE_MB)

    def _detect_mime(self, file_bytes: bytes, filename: str) -> str:
        detected = self._detect_by_magic(file_bytes, filename)
        if detected not in settings.supported_mime_types:
            raise UnsupportedFileTypeError(detected)
        return detected

    def _detect_by_magic(self, file_bytes: bytes, filename: str) -> str:
        # Try python-magic first (most reliable)
        try:
            import magic
            return magic.from_buffer(file_bytes, mime=True)
        except ImportError:
            pass
        except Exception:
            pass

        # Fallback: check magic bytes
        header = file_bytes[:8]
        for sig, mime in MAGIC_SIGNATURES.items():
            if header.startswith(sig):
                # ZIP-based: disambiguate DOCX vs XLSX by filename
                if mime == "application/zip":
                    ext = ("." + filename.rsplit(".", 1)[-1].lower()) if "." in filename else ""
                    return EXTENSION_MIME_MAP.get(ext, mime)
                return mime

        # Final fallback: extension
        ext = ("." + filename.rsplit(".", 1)[-1].lower()) if "." in filename else ""
        return EXTENSION_MIME_MAP.get(ext, "application/octet-stream")
