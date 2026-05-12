from __future__ import annotations

from paperlens.exports import export_paper
from paperlens.library import ingest_pdf
from paperlens.parsers import parse_paper
from paperlens.reading import generate_reading


def test_export_wiki_snippet_does_not_write_external_systems(tmp_path):
    pdf = tmp_path / "sample.pdf"
    pdf.write_bytes(b"%PDF-1.4\n(Attention mechanisms are useful.)\n")
    library = tmp_path / "library"
    record, _ = ingest_pdf(library, pdf=pdf, title="Attention Paper", arxiv_id="1706.03762")
    parse_paper(library, record)
    generate_reading(library, record, mode="quick")

    snippet = export_paper(library, record, fmt="wiki-snippet")

    assert "PaperLens ID" in snippet
    assert "Attention Paper" in snippet
    assert "https://arxiv.org/abs/1706.03762" in snippet


def test_export_shared_card_is_proposal(tmp_path):
    pdf = tmp_path / "sample.pdf"
    pdf.write_bytes(b"%PDF-1.4\n(Attention mechanisms are useful.)\n")
    library = tmp_path / "library"
    record, _ = ingest_pdf(library, pdf=pdf, title="Attention Paper")
    parse_paper(library, record)
    generate_reading(library, record, mode="quick")

    card = export_paper(library, record, fmt="shared-card")

    assert "Status: proposal only" in card
    assert "Do not promote without user confirmation" in card
