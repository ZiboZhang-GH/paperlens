"""Small local search over PaperLens records and cards."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from paperlens.library import PaperRecord, list_papers, paper_directory


@dataclass(frozen=True)
class SearchResult:
    paper_id: str
    title: str
    score: int
    reason: str

    def to_dict(self) -> dict:
        return {
            "paper_id": self.paper_id,
            "title": self.title,
            "score": self.score,
            "reason": self.reason,
        }


def query_library(
    library: Path,
    query: str,
    *,
    limit: int = 10,
    include_confidential: bool = False,
) -> list[SearchResult]:
    terms = _terms(query)
    if not terms:
        return []
    results = []
    for record in list_papers(library):
        if _is_confidential(library, record) and not include_confidential:
            continue
        haystack = _record_text(library, record)
        score = sum(haystack.count(term) for term in terms)
        if score <= 0:
            continue
        results.append(
            SearchResult(
                paper_id=record.paper_id,
                title=record.title,
                score=score,
                reason=_reason(haystack, terms),
            )
        )
    results.sort(key=lambda item: (-item.score, item.paper_id))
    return results[:limit]


def _record_text(library: Path, record: PaperRecord) -> str:
    parts = [
        record.title,
        record.arxiv_id,
        record.doi,
        record.venue,
        record.year,
        record.publisher,
        " ".join(record.authors),
        " ".join(record.tags),
    ]
    card_path = paper_directory(library, record) / "cards" / "paper_card.json"
    if card_path.exists():
        try:
            card = json.loads(card_path.read_text(encoding="utf-8"))
            parts.append(str(card.get("summary", "")))
            parts.extend(str(tag) for tag in card.get("tags", []))
        except json.JSONDecodeError:
            parts.append("")
    return " ".join(parts).lower()


def _is_confidential(library: Path, record: PaperRecord) -> bool:
    card_path = paper_directory(library, record) / "cards" / "paper_card.json"
    if not card_path.exists():
        return False
    try:
        card = json.loads(card_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return False
    return bool(card.get("confidential", False))


def _terms(query: str) -> list[str]:
    return [term for term in re.findall(r"[a-zA-Z0-9]+", query.lower()) if len(term) > 1]


def _reason(haystack: str, terms: list[str]) -> str:
    matched = [term for term in terms if term in haystack]
    return "matched: " + ", ".join(matched[:8])
