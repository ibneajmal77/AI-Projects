from fastapi import HTTPException, status


class DocAIException(Exception):
    """Base application exception."""
    def __init__(self, message: str, code: str = "INTERNAL_ERROR"):
        self.message = message
        self.code = code
        super().__init__(message)


class AuthenticationError(DocAIException):
    def __init__(self, message: str = "Authentication failed"):
        super().__init__(message, "AUTHENTICATION_ERROR")


class AuthorizationError(DocAIException):
    def __init__(self, message: str = "Insufficient permissions"):
        super().__init__(message, "AUTHORIZATION_ERROR")


class TenantNotFoundError(DocAIException):
    def __init__(self, tenant_id: str):
        super().__init__(f"Tenant not found: {tenant_id}", "TENANT_NOT_FOUND")


class DocumentNotFoundError(DocAIException):
    def __init__(self, document_id: str):
        super().__init__(f"Document not found: {document_id}", "DOCUMENT_NOT_FOUND")


class DuplicateDocumentError(DocAIException):
    def __init__(self, content_hash: str):
        super().__init__(f"Document already processed: {content_hash}", "DUPLICATE_DOCUMENT")


class FileTooLargeError(DocAIException):
    def __init__(self, size_mb: float, limit_mb: int):
        super().__init__(
            f"File size {size_mb:.1f}MB exceeds limit of {limit_mb}MB", "FILE_TOO_LARGE"
        )


class UnsupportedFileTypeError(DocAIException):
    def __init__(self, mime_type: str):
        super().__init__(f"Unsupported file type: {mime_type}", "UNSUPPORTED_FILE_TYPE")


class OCRError(DocAIException):
    def __init__(self, engine: str, detail: str):
        super().__init__(f"OCR failed [{engine}]: {detail}", "OCR_ERROR")


class ExtractionError(DocAIException):
    def __init__(self, detail: str, attempt: int):
        super().__init__(f"Extraction failed (attempt {attempt}): {detail}", "EXTRACTION_ERROR")


class ExtractionExhaustedError(DocAIException):
    def __init__(self, doc_id: str):
        super().__init__(
            f"Extraction exhausted all retries for document {doc_id}", "EXTRACTION_EXHAUSTED"
        )


class ValidationError(DocAIException):
    def __init__(self, fields: list[str]):
        super().__init__(f"Validation failed for fields: {fields}", "VALIDATION_ERROR")


class StorageError(DocAIException):
    def __init__(self, operation: str, detail: str):
        super().__init__(f"Storage error during {operation}: {detail}", "STORAGE_ERROR")


# FastAPI HTTP exception helpers
def http_401() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )


def http_403() -> HTTPException:
    return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")


def http_404(resource: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{resource} not found")


def http_409(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


def http_422(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=detail)
