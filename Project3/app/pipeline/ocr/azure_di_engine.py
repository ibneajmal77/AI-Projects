import asyncio
import time

from app.config import settings
from app.pipeline.ocr.base import BaseOCREngine, OCRResult, PageContent


class AzureDocumentIntelligenceEngine(BaseOCREngine):
    """Azure Form Recognizer (Document Intelligence) — handles scanned docs, complex tables, forms.

    The Azure SDK is synchronous, so calls are wrapped in asyncio.to_thread to
    avoid blocking the event loop.
    """

    @property
    def engine_name(self) -> str:
        return "azure_document_intelligence"

    @property
    def supported_mime_types(self) -> set[str]:
        return {
            "application/pdf",
            "image/png",
            "image/jpeg",
            "image/tiff",
        }

    async def extract(self, file_bytes: bytes, mime_type: str) -> OCRResult:
        return await asyncio.to_thread(self._sync_extract, file_bytes)

    def _sync_extract(self, file_bytes: bytes) -> OCRResult:
        from azure.ai.documentintelligence import DocumentIntelligenceClient
        from azure.ai.documentintelligence.models import AnalyzeDocumentRequest
        from azure.core.credentials import AzureKeyCredential

        client = DocumentIntelligenceClient(
            endpoint=settings.AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT,
            credential=AzureKeyCredential(settings.AZURE_DOCUMENT_INTELLIGENCE_KEY),
        )

        start = time.monotonic()

        poller = client.begin_analyze_document(
            "prebuilt-layout",
            analyze_request=AnalyzeDocumentRequest(bytes_source=file_bytes),
        )
        result = poller.result()

        pages: list[PageContent] = []
        page_texts: dict[int, list[str]] = {}
        page_tables: dict[int, list[dict]] = {}
        page_kv: dict[int, dict[str, str]] = {}

        for page in result.pages or []:
            pn = page.page_number
            lines = [line.content for line in (page.lines or [])]
            page_texts[pn] = lines
            page_tables[pn] = []
            page_kv[pn] = {}

        for table in result.tables or []:
            first_page = table.bounding_regions[0].page_number if table.bounding_regions else 1
            rows: dict[int, dict[int, str]] = {}
            for cell in table.cells or []:
                rows.setdefault(cell.row_index, {})[cell.column_index] = cell.content
            structured = {"rows": [
                [rows[r].get(c, "") for c in range(table.column_count)]
                for r in range(table.row_count)
            ]}
            page_tables.setdefault(first_page, []).append(structured)

        for kv_pair in result.key_value_pairs or []:
            if kv_pair.key and kv_pair.value:
                first_page = 1
                if kv_pair.key.bounding_regions:
                    first_page = kv_pair.key.bounding_regions[0].page_number
                page_kv.setdefault(first_page, {})[kv_pair.key.content] = kv_pair.value.content

        for pn in sorted(page_texts.keys()):
            text = "\n".join(page_texts[pn])
            pages.append(PageContent(
                page_number=pn,
                text=text,
                tables=page_tables.get(pn, []),
                key_value_pairs=page_kv.get(pn, {}),
                confidence=0.95,
            ))

        duration_ms = int((time.monotonic() - start) * 1000)
        return OCRResult.from_pages(self.engine_name, pages, duration_ms)
