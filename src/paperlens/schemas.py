"""Planned schema names and mode identifiers.

The first implementation keeps these as lightweight constants. Concrete JSON
Schema files and validators will be added before parser and LLM backends become
stable.
"""

from __future__ import annotations

SCHEMA_NAMES = [
    "paper.json",
    "document.json",
    "sections.json",
    "references.json",
    "citations.json",
    "claims.json",
    "experiments.json",
    "formulas.json",
    "paper_card.json",
    "quality_report.json",
]

DEPTHS = ["skim", "quick", "standard", "deep"]

PROFILES = ["default", "reviewer", "reproduction", "idea", "related-work"]


def supported_depths() -> list[str]:
    return list(DEPTHS)


def supported_profiles() -> list[str]:
    return list(PROFILES)

