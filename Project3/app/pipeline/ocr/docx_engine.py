"""Handles DOCX, XLSX, HTML, and EML — converts to text/tables before pipeline processing.

These formats have native text and do not need OCR. They are converted here
and returned as OCRResult so the rest of the pipeline treats them uniformly.
"""

import time
from email import message_from_bytes
from html.parser import HTMLParser
from io import BytesIO

from app.pipeline.ocr.base import BaseOCREngine, OCRResult, PageContent


class DocxEngine(BaseOCREngine):
    @property
    def engine_name(self) -> str:
        return "python_docx"

    @property
    def supported_mime_types(self) -> set[str]:
        return {
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        }

    async def extract(self, file_bytes: bytes, mime_type: str) -> OCRResult:
        from docx import Document as DocxDocument

        start = time.monotonic()
        doc = DocxDocument(BytesIO(file_bytes))
        full_text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())

        tables = []
        for table in doc.tables:
            rows = [[cell.text.strip() for cell in row.cells] for row in table.rows]
            tables.append({"rows": rows})

        page = PageContent(
            page_number=1, text=full_text, tables=tables, confidence=1.0
        )
        duration_ms = int((time.monotonic() - start) * 1000)
        return OCRResult.from_pages(self.engine_name, [page], duration_ms)


class XlsxEngine(BaseOCREngine):
    @property
    def engine_name(self) -> str:
        return "openpyxl"

    @property
    def supported_mime_types(self) -> set[str]:
        return {
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        }

    async def extract(self, file_bytes: bytes, mime_type: str) -> OCRResult:
        from openpyxl import load_workbook

        start = time.monotonic()
        wb = load_workbook(BytesIO(file_bytes), read_only=True, data_only=True)
        pages: list[PageContent] = []

        for i, sheet_name in enumerate(wb.sheetnames):
            ws = wb[sheet_name]
            rows = []
            for row in ws.iter_rows():
                rows.append([str(cell.value or "") for cell in row])
            text = f"Sheet: {sheet_name}\n" + "\n".join("\t".join(row) for row in rows)
            pages.append(PageContent(
                page_number=i + 1,
                text=text,
                tables=[{"rows": rows}],
                confidence=1.0,
            ))

        duration_ms = int((time.monotonic() - start) * 1000)
        return OCRResult.from_pages(self.engine_name, pages or [PageContent(1, "")], duration_ms)


class _HTMLTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._parts: list[str] = []

    def handle_data(self, data: str) -> None:
        stripped = data.strip()
        if stripped:
            self._parts.append(stripped)

    def get_text(self) -> str:
        return "\n".join(self._parts)


class HtmlEngine(BaseOCREngine):
    @property
    def engine_name(self) -> str:
        return "html_parser"

    @property
    def supported_mime_types(self) -> set[str]:
        return {"text/html"}

    async def extract(self, file_bytes: bytes, mime_type: str) -> OCRResult:
        start = time.monotonic()
        parser = _HTMLTextExtractor()
        parser.feed(file_bytes.decode("utf-8", errors="replace"))
        text = parser.get_text()
        page = PageContent(page_number=1, text=text, confidence=1.0)
        duration_ms = int((time.monotonic() - start) * 1000)
        return OCRResult.from_pages(self.engine_name, [page], duration_ms)


class EmlEngine(BaseOCREngine):
    @property
    def engine_name(self) -> str:
        return "email_parser"

    @property
    def supported_mime_types(self) -> set[str]:
        return {"message/rfc822"}

    async def extract(self, file_bytes: bytes, mime_type: str) -> OCRResult:
        start = time.monotonic()
        msg = message_from_bytes(file_bytes)
        parts: list[str] = []

        subject = msg.get("Subject", "")
        sender = msg.get("From", "")
        recipient = msg.get("To", "")
        if subject:
            parts.append(f"Subject: {subject}")
        if sender:
            parts.append(f"From: {sender}")
        if recipient:
            parts.append(f"To: {recipient}")

        if msg.is_multipart():
            for part in msg.walk():
                ct = part.get_content_type()
                if ct == "text/plain":
                    payload = part.get_payload(decode=True)
                    if payload:
                        parts.append(payload.decode("utf-8", errors="replace"))
        else:
            payload = msg.get_payload(decode=True)
            if payload:
                parts.append(payload.decode("utf-8", errors="replace"))

        page = PageContent(page_number=1, text="\n".join(parts), confidence=1.0)
        duration_ms = int((time.monotonic() - start) * 1000)
        return OCRResult.from_pages(self.engine_name, [page], duration_ms)
