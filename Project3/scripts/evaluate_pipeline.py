"""Evaluate pipeline extraction accuracy against a golden dataset.

Usage:
    python scripts/evaluate_pipeline.py --dataset tests/golden_dataset/ --doc-type invoice
"""

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))


async def evaluate(dataset_dir: str, doc_type: str | None) -> None:
    from app.pipeline.classification.classifier import DocumentClassifier
    from app.pipeline.confidence.scorer import ConfidenceScorer
    from app.pipeline.extraction.chunker import DocumentChunker
    from app.pipeline.extraction.extractor import DocumentExtractor
    from app.pipeline.ocr.router import OCRRouter
    from app.pipeline.pii.anonymizer import PIIAnonymizer
    from app.pipeline.validation.ge_validator import StatisticalValidator
    from app.pipeline.validation.pydantic_validator import SchemaValidator

    dataset_path = Path(dataset_dir)
    pdf_files = list(dataset_path.glob("*.pdf"))
    if not pdf_files:
        print(f"No PDF files found in {dataset_dir}")
        return

    ocr = OCRRouter()
    pii = PIIAnonymizer()
    classifier = DocumentClassifier()
    chunker = DocumentChunker()
    extractor = DocumentExtractor()
    scorer = ConfidenceScorer()
    validator = SchemaValidator()
    ge_validator = StatisticalValidator()

    results = []
    for pdf_path in pdf_files:
        print(f"\nProcessing: {pdf_path.name}")
        file_bytes = pdf_path.read_bytes()

        ocr_result = await ocr.extract(file_bytes, "application/pdf")
        pii_result = pii.analyze_and_mask(ocr_result.full_text)
        classification = await classifier.classify(pii_result.masked_text)
        actual_type = doc_type or classification.document_type

        chunks = chunker.chunk(ocr_result)
        extraction = await extractor.extract(chunks, actual_type)
        score = scorer.score(extraction.raw_json, actual_type)
        ge = ge_validator.validate(actual_type, extraction.raw_json)

        result = {
            "file": pdf_path.name,
            "classified_as": classification.document_type,
            "classification_confidence": classification.confidence,
            "overall_confidence": score.overall_confidence,
            "needs_review": score.needs_review,
            "low_confidence_fields": score.low_confidence_fields,
            "ge_success_rate": round(ge.success_rate, 3),
            "ge_failures": ge.failures,
            "cost_usd": extraction.cost_usd,
        }
        results.append(result)
        print(f"  Classified: {result['classified_as']} ({result['classification_confidence']:.0%})")
        print(f"  Confidence: {result['overall_confidence']:.0%} | Review needed: {result['needs_review']}")
        print(f"  GE pass rate: {result['ge_success_rate']:.0%}")

    if results:
        avg_confidence = sum(r["overall_confidence"] for r in results) / len(results)
        review_rate = sum(1 for r in results if r["needs_review"]) / len(results)
        total_cost = sum(r["cost_usd"] for r in results)

        print(f"\n{'='*50}")
        print(f"EVALUATION SUMMARY ({len(results)} documents)")
        print(f"{'='*50}")
        print(f"  Average confidence:  {avg_confidence:.1%}")
        print(f"  Review rate:         {review_rate:.1%}")
        print(f"  Total LLM cost:      ${total_cost:.4f}")
        print(f"  Extraction accuracy: {(1 - review_rate):.1%}")

        output_path = dataset_path / "evaluation_results.json"
        with open(output_path, "w") as f:
            json.dump(results, f, indent=2, default=str)
        print(f"\nResults saved to {output_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", default="tests/golden_dataset/")
    parser.add_argument("--doc-type", default=None)
    args = parser.parse_args()
    asyncio.run(evaluate(args.dataset, args.doc_type))
