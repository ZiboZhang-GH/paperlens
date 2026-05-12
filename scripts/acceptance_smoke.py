#!/usr/bin/env python3
"""Run a local end-to-end PaperLens smoke check.

This script uses only synthetic content. It does not require network access,
private PDFs, parser extras, or an LLM endpoint.
"""

from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

from paperlens.cli import main as paperlens_main


SYNTHETIC_PDF = b"""%PDF-1.4
1 0 obj
<< /Type /Catalog /Pages 2 0 R >>
endobj
2 0 obj
<< /Type /Pages /Kids [3 0 R] /Count 1 >>
endobj
3 0 obj
<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R >>
endobj
4 0 obj
<< /Length 260 >>
stream
BT
/F1 12 Tf
72 720 Td
(Synthetic PaperLens Evaluation Paper) Tj
72 700 Td
(This synthetic paper studies an auditable workflow for reading research papers.) Tj
72 680 Td
(The method combines metadata capture parser quality reports and structured reading artifacts.) Tj
72 660 Td
(The experiment validates that init add ingest parse read and export run locally.) Tj
ET
endstream
endobj
trailer
<< /Root 1 0 R >>
%%EOF
"""


def run_smoke(root: Path) -> dict[str, str]:
    if root.exists() and any(root.iterdir()):
        raise RuntimeError(f"smoke root must be empty: {root}")
    root.mkdir(parents=True, exist_ok=True)
    library = root / "library"
    pdf = root / "synthetic-paper.pdf"
    export_path = root / "export.md"
    pdf.write_bytes(SYNTHETIC_PDF)

    _run(["init", "--library", str(library)])
    _run(["add", "--library", str(library), "--resolve", "Synthetic Metadata Only Paper"])
    _run(
        [
            "ingest",
            "--library",
            str(library),
            "--pdf",
            str(pdf),
            "--title",
            "Synthetic PaperLens Evaluation Paper",
            "--tag",
            "smoke",
        ]
    )

    record = _record_by_title(library, "Synthetic PaperLens Evaluation Paper")
    paper_id = record["paper_id"]
    _run(["parse", "--library", str(library), "--paper", paper_id, "--backend", "basic"])
    _run(["read", "--library", str(library), "--paper", paper_id, "--mode", "standard"])
    _run(
        [
            "export",
            "--library",
            str(library),
            "--paper",
            paper_id,
            "--format",
            "wiki-snippet",
            "--output",
            str(export_path),
        ]
    )

    paper_dir = library / "papers" / f"{paper_id}_{record['slug']}"
    expected = [
        paper_dir / "metadata.json",
        paper_dir / "source" / "source_manifest.json",
        paper_dir / "parsed" / "document.json",
        paper_dir / "cards" / "paper_card.json",
        paper_dir / "report" / "FULL_REPORT.md",
        export_path,
    ]
    missing = [str(path) for path in expected if not path.exists()]
    if missing:
        raise RuntimeError("smoke check missing outputs: " + ", ".join(missing))

    return {
        "root": str(root),
        "library": str(library),
        "paper_id": paper_id,
        "export": str(export_path),
    }


def _run(args: list[str]) -> None:
    code = paperlens_main(args)
    if code != 0:
        raise RuntimeError(f"paperlens {' '.join(args)} exited with {code}")


def _record_by_title(library: Path, title: str) -> dict[str, str]:
    index = json.loads((library / "index" / "papers.json").read_text(encoding="utf-8"))
    for paper in index.get("papers", []):
        if paper.get("title") == title:
            return paper
    raise RuntimeError(f"smoke check did not create expected paper record: {title}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Run PaperLens local smoke acceptance.")
    parser.add_argument("--root", type=Path, default=None, help="Output root. Defaults to a temp directory.")
    args = parser.parse_args()

    root = args.root or Path(tempfile.mkdtemp(prefix="paperlens-smoke-"))
    result = run_smoke(root)
    print(json.dumps({"ok": True, **result}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
