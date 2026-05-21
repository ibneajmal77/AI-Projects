from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class PageContent:
    page_number: int
    text: str
    tables: list[dict] = field(default_factory=list)  # list of {rows: [[cell, ...], ...]}
    key_value_pairs: dict[str, str] = field(default_factory=dict)
    confidence: float = 1.0
    width_px: int | None = None
    height_px: int | None = None


@dataclass
class OCRResult:
    engine: str
    pages: list[PageContent]
    full_text: str
    total_pages: int
    has_tables: bool
    has_forms: bool
    language_detected: str | None = None
    duration_ms: int = 0

    @classmethod
    def from_pages(cls, engine: str, pages: list[PageContent], duration_ms: int = 0) -> "OCRResult":
        full_text = "\n\n".join(p.text for p in pages if p.text)
        has_tables = any(p.tables for p in pages)
        has_forms = any(p.key_value_pairs for p in pages)
        return cls(
            engine=engine,
            pages=pages,
            full_text=full_text,
            total_pages=len(pages),
            has_tables=has_tables,
            has_forms=has_forms,
            duration_ms=duration_ms,
        )


class BaseOCREngine(ABC):
    """Contract that every OCR backend must implement."""

    @property
    @abstractmethod
    def engine_name(self) -> str: ...

    @abstractmethod
    async def extract(self, file_bytes: bytes, mime_type: str) -> OCRResult: ...

    def supports_mime_type(self, mime_type: str) -> bool:
        return mime_type in self.supported_mime_types

    @property
    @abstractmethod
    def supported_mime_types(self) -> set[str]: ...
