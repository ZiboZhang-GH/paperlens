"""Rubric registry scaffold for reviewer profile."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Rubric:
    rubric_id: str
    family: str
    venue_name: str
    stale_after_days: int
    refresh_mode: str = "refresh-if-stale"
    confidence: str = "scaffold"

    def to_dict(self) -> dict:
        return {
            "rubric_id": self.rubric_id,
            "family": self.family,
            "venue_name": self.venue_name,
            "stale_after_days": self.stale_after_days,
            "refresh_mode": self.refresh_mode,
            "confidence": self.confidence,
            "last_checked": None,
            "source_urls": [],
            "notes": "scaffold rubric; official guideline refresh not implemented",
        }


RUBRICS = {
    "generic-conference": Rubric("generic-conference", "generic", "Generic Conference", 90),
    "generic-journal": Rubric("generic-journal", "generic", "Generic Journal", 180),
    "ml-ai-conference": Rubric("ml-ai-conference", "ai-ml", "ML/AI Conference", 90),
    "systems-conference": Rubric("systems-conference", "systems", "Systems Conference", 90),
    "theory-paper": Rubric("theory-paper", "generic", "Theory Paper", 90),
    "empirical-paper": Rubric("empirical-paper", "generic", "Empirical Paper", 90),
    "benchmark-paper": Rubric("benchmark-paper", "generic", "Benchmark Paper", 90),
    "survey-paper": Rubric("survey-paper", "generic", "Survey Paper", 180),
    "position-paper": Rubric("position-paper", "generic", "Position Paper", 90),
    "ieee": Rubric("ieee", "ieee", "IEEE Family", 180),
    "acm": Rubric("acm", "acm", "ACM Family", 180),
    "acl": Rubric("acl", "acl", "ACL Family", 90),
    "cvf": Rubric("cvf", "cvf", "CVF Family", 90),
    "springer": Rubric("springer", "springer", "Springer Family", 180),
    "elsevier": Rubric("elsevier", "elsevier", "Elsevier Family", 180),
    "nature": Rubric("nature", "nature", "Nature Family", 180),
    "science": Rubric("science", "science", "Science Family", 180),
    "cell": Rubric("cell", "cell", "Cell Family", 180),
}


def list_rubrics() -> list[dict]:
    return [rubric.to_dict() for rubric in sorted(RUBRICS.values(), key=lambda item: item.rubric_id)]


def check_rubric(venue: str) -> dict:
    key = venue.strip().lower()
    rubric = RUBRICS.get(key)
    if rubric is None:
        return {
            "venue": venue,
            "status": "unknown",
            "checked_at": date.today().isoformat(),
            "message": "rubric not found; create a custom rubric from official sources before use",
        }
    payload = rubric.to_dict()
    payload.update(
        {
            "status": "available-scaffold",
            "checked_at": date.today().isoformat(),
            "message": "offline scaffold available; official source refresh not implemented",
        }
    )
    return payload

