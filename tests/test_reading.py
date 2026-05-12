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


def test_generate_deep_reviewer_confidential_outputs_profile_artifacts(tmp_path):
    pdf = tmp_path / "sample.pdf"
    pdf.write_bytes(b"%PDF-1.4\n(Hello from a minimal sample paper body.)\n")
    library = tmp_path / "library"
    record, _ = ingest_pdf(library, pdf=pdf, title="Sample Paper")
    parse_paper(library, record)

    generate_reading(library, record, mode="deep", profile="reviewer", confidential=True)

    paper_dir = paper_directory(library, record)
    card = json.loads((paper_dir / "cards" / "paper_card.json").read_text())
    assert card["confidential"] is True
    assert (paper_dir / "cards" / "claims.json").exists()
    assert (paper_dir / "cards" / "experiments.json").exists()
    review = (paper_dir / "report" / "07_reviewer_profile.md").read_text()
    assert "does not edit source text" in review
