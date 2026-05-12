from __future__ import annotations

from scripts.acceptance_smoke import run_smoke


def test_acceptance_smoke_script(tmp_path):
    result = run_smoke(tmp_path / "smoke")

    assert result["paper_id"].startswith("PL-")
    assert result["export"].endswith("export.md")
