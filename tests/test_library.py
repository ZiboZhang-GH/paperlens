from __future__ import annotations

import json

from paperlens.library import add_paper, ingest_pdf, list_papers, paper_directory


def test_add_paper_creates_record_and_deduplicates_title(tmp_path):
    library = tmp_path / "library"
    first, created = add_paper(library, title="Attention Is All You Need", arxiv_id="1706.03762")
    second, second_created = add_paper(
        library,
        title="Attention is all you need",
        arxiv_id="1706.03762",
    )

    assert created is True
    assert second_created is False
    assert second.paper_id == first.paper_id
    assert list_papers(library) == [first]
    assert (paper_directory(library, first) / "metadata.json").exists()


def test_add_paper_stores_extended_metadata(tmp_path):
    library = tmp_path / "library"

    record, created = add_paper(
        library,
        title="Extended Metadata Paper",
        pdf_url="https://example.org/paper.pdf",
        abstract="A short abstract.",
        authors=["Ada Lovelace", "Grace Hopper"],
        venue="Journal of Tests",
        year="2025",
        publisher="Test Publisher",
    )

    assert created is True
    metadata = json.loads((paper_directory(library, record) / "metadata.json").read_text())
    assert metadata["pdf_url"] == "https://example.org/paper.pdf"
    assert metadata["abstract"] == "A short abstract."
    assert metadata["authors"] == ["Ada Lovelace", "Grace Hopper"]
    assert metadata["venue"] == "Journal of Tests"
    assert metadata["year"] == "2025"
    assert metadata["publisher"] == "Test Publisher"


def test_ingest_pdf_records_source_manifest(tmp_path):
    pdf = tmp_path / "sample.pdf"
    pdf.write_bytes(b"%PDF-1.4\n% sample\n")
    library = tmp_path / "library"

    record, created = ingest_pdf(library, pdf=pdf, title="Sample Paper")

    assert created is True
    paper_dir = paper_directory(library, record)
    manifest = json.loads((paper_dir / "source" / "source_manifest.json").read_text())
    metadata = json.loads((paper_dir / "metadata.json").read_text())
    assert manifest["source_type"] == "pdf"
    assert manifest["sha256"]
    assert manifest["size_bytes"] == pdf.stat().st_size
    assert metadata["source_pdf"] == "source/paper.pdf"
    assert (paper_dir / "source" / "paper.pdf").exists()
