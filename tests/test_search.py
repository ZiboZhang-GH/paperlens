from __future__ import annotations

from paperlens.library import ingest_pdf
from paperlens.parsers import parse_paper
from paperlens.reading import generate_reading
from paperlens.search import query_library


def test_query_library_finds_card_summary(tmp_path):
    pdf = tmp_path / "attention.pdf"
    pdf.write_bytes(b"%PDF-1.4\n(Attention mechanisms are useful for sequence modeling.)\n")
    library = tmp_path / "library"
    record, _ = ingest_pdf(library, pdf=pdf, title="Attention Paper")
    parse_paper(library, record)
    generate_reading(library, record, mode="quick")

    results = query_library(library, "sequence attention")

    assert results
    assert results[0].paper_id == record.paper_id


def test_query_library_excludes_confidential_by_default(tmp_path):
    pdf = tmp_path / "attention.pdf"
    pdf.write_bytes(b"%PDF-1.4\n(Confidential attention mechanisms.)\n")
    library = tmp_path / "library"
    record, _ = ingest_pdf(library, pdf=pdf, title="Confidential Attention")
    parse_paper(library, record)
    generate_reading(library, record, mode="deep", profile="reviewer", confidential=True)

    assert query_library(library, "attention") == []
    assert query_library(library, "attention", include_confidential=True)
