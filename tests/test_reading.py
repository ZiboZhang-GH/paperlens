from __future__ import annotations

import json

from paperlens.library import ingest_pdf, paper_directory
from paperlens.parsers import parse_paper
from paperlens.reading import generate_reading


def test_generate_quick_reading_outputs_card_and_markdown(tmp_path):
    pdf = tmp_path / "sample.pdf"
    pdf.write_bytes(b"%PDF-1.4\n(Hello from a minimal sample paper body.)\n")
    library = tmp_path / "library"
    record, _ = ingest_pdf(library, pdf=pdf, title="Sample Paper")
    parse_paper(library, record)

    result = generate_reading(library, record, mode="quick")

    paper_dir = paper_directory(library, record)
    card = json.loads((paper_dir / "cards" / "paper_card.json").read_text())
    assert result.status == "ok"
    assert card["paper_id"] == record.paper_id
    assert "Hello from" in card["summary"]
    assert (paper_dir / "report" / "00_quick.md").exists()


def test_generate_standard_reading_outputs_six_sections(tmp_path):
    pdf = tmp_path / "sample.pdf"
    pdf.write_bytes(b"%PDF-1.4\n(Hello from a minimal sample paper body.)\n")
    library = tmp_path / "library"
    record, _ = ingest_pdf(library, pdf=pdf, title="Sample Paper")
    parse_paper(library, record)

    result = generate_reading(library, record, mode="standard", profile="idea")

    paper_dir = paper_directory(library, record)
    assert len([path for path in result.outputs if path.startswith("report/0")]) == 7
    assert (paper_dir / "report" / "01_problem_motivation.md").exists()
    assert (paper_dir / "report" / "FULL_REPORT.md").exists()
    manifest = json.loads((paper_dir / "logs" / "read_standard_idea.json").read_text())
    assert manifest["profile"] == "idea"


def test_standard_related_work_includes_prior_context(tmp_path):
    library = tmp_path / "library"
    prior_pdf = tmp_path / "prior.pdf"
    current_pdf = tmp_path / "current.pdf"
    prior_pdf.write_bytes(b"%PDF-1.4\n(Transformer attention mechanisms improve sequence models.)\n")
    current_pdf.write_bytes(b"%PDF-1.4\n(This paper studies attention mechanisms for comparison.)\n")
    prior, _ = ingest_pdf(library, pdf=prior_pdf, title="Transformer Attention Mechanisms")
    current, _ = ingest_pdf(library, pdf=current_pdf, title="Attention Mechanism Survey")
    parse_paper(library, prior)
    parse_paper(library, current)
    generate_reading(library, prior, mode="quick")

    generate_reading(library, current, mode="standard")

    current_dir = paper_directory(library, current)
    related = (current_dir / "report" / "04_related_work_comparison.md").read_text()
    assert "Local PaperLens Context" in related
    assert prior.paper_id in related
    assert "Transformer Attention Mechanisms" in related


def test_standard_related_work_excludes_confidential_context(tmp_path):
    library = tmp_path / "library"
    prior_pdf = tmp_path / "prior.pdf"
    current_pdf = tmp_path / "current.pdf"
    prior_pdf.write_bytes(b"%PDF-1.4\n(Private attention mechanism notes.)\n")
    current_pdf.write_bytes(b"%PDF-1.4\n(This paper studies attention mechanisms.)\n")
    prior, _ = ingest_pdf(library, pdf=prior_pdf, title="Private Attention Mechanism Notes")
    current, _ = ingest_pdf(library, pdf=current_pdf, title="Attention Mechanism Survey")
    parse_paper(library, prior)
    parse_paper(library, current)
    generate_reading(library, prior, mode="quick", confidential=True)

    generate_reading(library, current, mode="standard")

    current_dir = paper_directory(library, current)
    related = (current_dir / "report" / "04_related_work_comparison.md").read_text()
    assert prior.paper_id not in related
    assert "No prior PaperLens context found." in related


def test_generate_deep_reviewer_confidential_outputs_profile_artifacts(tmp_path):
    pdf = tmp_path / "sample.pdf"
    pdf.write_bytes(b"%PDF-1.4\n(Hello from a minimal sample paper body.)\n")
    library = tmp_path / "library"
    record, _ = ingest_pdf(library, pdf=pdf, title="Sample Paper")
    parse_paper(library, record)

    generate_reading(library, record, mode="deep", profile="reviewer", confidential=True, venue="ieee")

    paper_dir = paper_directory(library, record)
    card = json.loads((paper_dir / "cards" / "paper_card.json").read_text())
    assert card["confidential"] is True
    assert (paper_dir / "cards" / "claims.json").exists()
    assert (paper_dir / "cards" / "experiments.json").exists()
    review = (paper_dir / "report" / "07_reviewer_profile.md").read_text()
    manifest = json.loads((paper_dir / "logs" / "read_deep_reviewer.json").read_text())
    assert "does not edit source text" in review
    assert "IEEE Family" in review
    assert manifest["rubric"]["rubric_id"] == "ieee"
