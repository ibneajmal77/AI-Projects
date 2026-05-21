"""Long document chunking strategy.

Splits by page boundaries (not arbitrary token counts) to preserve
table/form context within a page. Overlap = N pages to catch
fields that span page breaks (e.g., signature on page 2, amount on page 1).
"""

from dataclasses import dataclass

from app.config import settings
from app.pipeline.ocr.base import OCRResult, PageContent


@dataclass
class DocumentChunk:
    chunk_index: int
    total_chunks: int
    pages: list[PageContent]
    text: str
    page_numbers: list[int]  # e.g. [1, 2, 3]
    is_first: bool
    is_last: bool


class DocumentChunker:
    def __init__(
        self,
        max_pages_per_chunk: int | None = None,
        overlap_pages: int | None = None,
    ):
        self._max_pages = max_pages_per_chunk or settings.MAX_PAGES_PER_CHUNK
        self._overlap = overlap_pages or settings.CHUNK_OVERLAP_PAGES

    def chunk(self, ocr_result: OCRResult) -> list[DocumentChunk]:
        pages = ocr_result.pages
        if not pages:
            return []

        # If document fits in one chunk — no splitting needed
        if len(pages) <= self._max_pages:
            return [
                DocumentChunk(
                    chunk_index=0,
                    total_chunks=1,
                    pages=pages,
                    text="\n\n".join(p.text for p in pages),
                    page_numbers=[p.page_number for p in pages],
                    is_first=True,
                    is_last=True,
                )
            ]

        chunks: list[DocumentChunk] = []
        step = self._max_pages - self._overlap
        starts = list(range(0, len(pages), step))

        for i, start in enumerate(starts):
            end = min(start + self._max_pages, len(pages))
            chunk_pages = pages[start:end]
            chunks.append(
                DocumentChunk(
                    chunk_index=i,
                    total_chunks=len(starts),
                    pages=chunk_pages,
                    text="\n\n".join(p.text for p in chunk_pages),
                    page_numbers=[p.page_number for p in chunk_pages],
                    is_first=(i == 0),
                    is_last=(i == len(starts) - 1),
                )
            )

        return chunks
