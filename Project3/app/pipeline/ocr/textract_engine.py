import asyncio
import time

from app.config import settings
from app.pipeline.ocr.base import BaseOCREngine, OCRResult, PageContent


class AWSTextractEngine(BaseOCREngine):
    """AWS Textract — for AWS-native deployments.

    boto3 is synchronous; wrapped in asyncio.to_thread.
    """

    @property
    def engine_name(self) -> str:
        return "aws_textract"

    @property
    def supported_mime_types(self) -> set[str]:
        return {"application/pdf", "image/png", "image/jpeg"}

    async def extract(self, file_bytes: bytes, mime_type: str) -> OCRResult:
        return await asyncio.to_thread(self._sync_extract, file_bytes)

    def _sync_extract(self, file_bytes: bytes) -> OCRResult:
        import boto3

        client = boto3.client(
            "textract",
            region_name=settings.AWS_REGION,
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        )

        start = time.monotonic()

        response = client.detect_document_text(Document={"Bytes": file_bytes})
        blocks = response.get("Blocks", [])

        page_lines: dict[int, list[str]] = {}
        for block in blocks:
            if block["BlockType"] == "LINE":
                pn = block.get("Page", 1)
                page_lines.setdefault(pn, []).append(block.get("Text", ""))

        pages = [
            PageContent(
                page_number=pn,
                text="\n".join(lines),
                confidence=0.90,
            )
            for pn, lines in sorted(page_lines.items())
        ]

        if not pages:
            pages = [PageContent(page_number=1, text="", confidence=0.0)]

        duration_ms = int((time.monotonic() - start) * 1000)
        return OCRResult.from_pages(self.engine_name, pages, duration_ms)
