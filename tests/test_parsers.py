from __future__ import annotations

import json

from paperlens.library import ingest_pdf, paper_directory
from paperlens.parsers import parse_paper


def test_parse_paper_writes_document_and_quality_report(tmp_path):
    pdf = tmp_path / "sample.pdf"
    pdf.write_bytes(b"%PDF-1.4\n(Hello from a minimal sample paper body.)\n")
    library = tmp_path / "library"
    record, _ = ingest_pdf(library, pdf=pdf, title="Sample Paper")

    result = parse_paper(library, record)

    paper_dir = paper_directory(library, record)
    document = json.loads((paper_dir / "parsed" / "document.json").read_text())
    quality = json.loads((paper_dir / "quality_report.json").read_text())
    assert result.status == "partial"
    assert document["parser"]["backend"] == "basic-pdf-fallback"
    assert "Hello from" in document["text"]
    assert quality["text_chars"] > 0
    assert (paper_dir / "QUALITY_REPORT.md").exists()


def test_parse_paper_reports_missing_pymupdf_backend(tmp_path):
    pdf = tmp_path / "sample.pdf"
    pdf.write_bytes(b"%PDF-1.4\n(Hello from a minimal sample paper body.)\n")
    library = tmp_path / "library"
    record, _ = ingest_pdf(library, pdf=pdf, title="Sample Paper")

    result = parse_paper(library, record, backend="pymupdf")

    assert result.status in {"ok", "error"}
    if result.status == "error":
        assert "PyMuPDF is not installed" in result.warnings[0]


def test_parse_paper_reports_missing_docling_backend(tmp_path):
    pdf = tmp_path / "sample.pdf"
    pdf.write_bytes(b"%PDF-1.4\n(Hello from a minimal sample paper body.)\n")
    library = tmp_path / "library"
    record, _ = ingest_pdf(library, pdf=pdf, title="Sample Paper")

    result = parse_paper(library, record, backend="docling")

    assert result.status in {"ok", "error"}
    if result.status == "error":
        assert (
            "Docling is not installed" in result.warnings[0]
            or "Docling parse failed" in result.warnings[0]
        )
