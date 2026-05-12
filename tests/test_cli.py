from __future__ import annotations

import json

from paperlens.cli import main
from paperlens.resolvers import ResolvedPaper


def test_modes_command(capsys):
    assert main(["modes"]) == 0
    out = capsys.readouterr().out
    assert "skim" in out
    assert "reviewer" in out


def test_schemas_command(capsys):
    assert main(["schemas"]) == 0
    out = capsys.readouterr().out
    assert "paper.json" in out
    assert "quality_report.json" in out


def test_add_and_list_commands(tmp_path, capsys):
    library = tmp_path / "library"
    assert main(["add", "--library", str(library), "--title", "Attention Is All You Need"]) == 0
    out = capsys.readouterr().out
    assert "Added: PL-" in out

    assert main(["list", "--library", str(library)]) == 0
    out = capsys.readouterr().out
    assert "Attention Is All You Need" in out


def test_add_resolve_title_command(tmp_path, capsys, monkeypatch):
    library = tmp_path / "library"
    monkeypatch.setattr(
        "paperlens.cli.resolve_input",
        lambda value: ResolvedPaper(source="title", title=value),
    )

    assert main(["add", "--library", str(library), "--resolve", "Resolved Paper Title"]) == 0
    out = capsys.readouterr().out
    assert "Resolved Paper Title" in out

    assert main(["list", "--library", str(library), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["papers"][0]["title"] == "Resolved Paper Title"


def test_add_resolve_doi_can_use_manual_title(tmp_path, capsys, monkeypatch):
    library = tmp_path / "library"
    monkeypatch.setattr(
        "paperlens.cli.resolve_input",
        lambda value: ResolvedPaper(source="doi", doi="10.1145/1234567.1234568"),
    )

    assert (
        main(
            [
                "add",
                "--library",
                str(library),
                "--resolve",
                "https://doi.org/10.1145/1234567.1234568",
                "--title",
                "DOI Paper",
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "DOI Paper" in out

    assert main(["list", "--library", str(library), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["papers"][0]["doi"] == "10.1145/1234567.1234568"


def test_ingest_missing_pdf_returns_error(tmp_path, capsys):
    missing = tmp_path / "missing.pdf"
    assert main(["ingest", "--library", str(tmp_path / "library"), "--pdf", str(missing)]) == 2
    out = capsys.readouterr().out
    assert "PDF not found" in out


def test_parse_missing_paper_returns_error(tmp_path, capsys):
    assert main(["parse", "--library", str(tmp_path / "library"), "--paper", "PL-2099-0001"]) == 2
    out = capsys.readouterr().out
    assert "Paper not found" in out


def test_read_requires_parse_first(tmp_path, capsys):
    library = tmp_path / "library"
    assert main(["add", "--library", str(library), "--title", "Sample Paper"]) == 0
    assert main(["read", "--library", str(library), "--paper", "PL-2026-0001"]) == 2
    out = capsys.readouterr().out
    assert "run parse first" in out


def test_query_empty_library(capsys, tmp_path):
    assert main(["query", "attention", "--library", str(tmp_path / "library")]) == 0
    out = capsys.readouterr().out
    assert "No matching papers" in out


def test_resolve_doi_cli(capsys, monkeypatch):
    monkeypatch.setattr(
        "paperlens.cli.resolve_input",
        lambda value: ResolvedPaper(source="doi", doi="10.1145/1234567.1234568"),
    )
    assert main(["resolve", "https://doi.org/10.1145/1234567.1234568"]) == 0
    out = capsys.readouterr().out
    assert "Source: doi" in out


def test_export_missing_paper_returns_error(tmp_path, capsys):
    assert (
        main(
            [
                "export",
                "--library",
                str(tmp_path / "library"),
                "--paper",
                "PL-2099-0001",
                "--format",
                "json",
            ]
        )
        == 2
    )
    out = capsys.readouterr().out
    assert "Paper not found" in out


def test_rubrics_commands(capsys):
    assert main(["rubrics", "list"]) == 0
    out = capsys.readouterr().out
    assert "ieee" in out

    assert main(["rubrics", "check", "--venue", "ieee"]) == 0
    out = capsys.readouterr().out
    assert "available-scaffold" in out


def test_llm_check_reports_missing_config(capsys, monkeypatch):
    monkeypatch.delenv("PAPERLENS_LLM_MODEL", raising=False)
    monkeypatch.delenv("PAPERLENS_LLM_API_KEY", raising=False)
    assert main(["llm", "check"]) == 2
    out = capsys.readouterr().out
    assert "PAPERLENS_LLM_MODEL" in out
