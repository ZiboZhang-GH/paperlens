from __future__ import annotations

from paperlens.schemas import SCHEMA_NAMES, supported_depths, supported_profiles


def test_planned_schemas_are_unique():
    assert len(SCHEMA_NAMES) == len(set(SCHEMA_NAMES))


def test_depths_and_profiles_include_initial_contract():
    assert supported_depths() == ["skim", "quick", "standard", "deep"]
    assert supported_profiles() == [
        "default",
        "reviewer",
        "reproduction",
        "idea",
        "related-work",
    ]

