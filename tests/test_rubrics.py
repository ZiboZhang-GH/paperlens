from __future__ import annotations

from paperlens.rubrics import check_rubric, list_rubrics


def test_list_rubrics_includes_major_families():
    ids = {item["rubric_id"] for item in list_rubrics()}
    assert "ieee" in ids
    assert "nature" in ids
    assert "science" in ids
    assert "ml-ai-conference" in ids


def test_check_known_and_unknown_rubrics():
    assert check_rubric("ieee")["status"] == "available-scaffold"
    assert check_rubric("unknown-venue")["status"] == "unknown"
